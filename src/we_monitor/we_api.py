"""Official Telecom Egypt (WE / my.te.eg) 2026 E-Channel API client with human-entered CAPTCHA."""

from __future__ import annotations

import contextlib
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import requests

from we_monitor.config import data_paths
from we_monitor.crypto import load_encrypted_json, save_encrypted_json

if TYPE_CHECKING:
    from we_monitor.telemetry import QuotaStore, UsageTracker

PORTAL_URL = "https://my.te.eg/"
SITE_ORIGIN = "https://my.te.eg"
API_BASE = "https://api-my.te.eg/echannel/service/besapp/base/rest/busiservice"
CAPTCHA_URL = "https://captcha.te.eg/api/Captcha/GenerateCaptcha"

UA_CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_ARABIC_DIGITS_MAP = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
    "01234567890123456789",
)


class WeApiError(Exception):
    """Structured WE API error carrying an actionable `kind` classification."""

    def __init__(self, message: str, kind: str = "error") -> None:
        super().__init__(message)
        self.kind = kind


def normalize_landline(raw: str) -> str:
    """Normalize an Egyptian landline number (supports Arabic-Indic digits and +20/20 prefix)."""
    digits = re.sub(r"\D+", "", (raw or "").translate(_ARABIC_DIGITS_MAP))
    if digits.startswith("0020") and len(digits) in (12, 13, 14):
        rest = digits[4:]
        digits = rest if rest.startswith("0") else ("0" + rest)
    elif digits.startswith("200") and len(digits) in (11, 12):
        digits = digits[2:]
    elif digits.startswith("20") and len(digits) in (10, 11):
        digits = "0" + digits[2:]
    if not (digits.startswith("0") and not digits.startswith("00") and len(digits) in (9, 10)):
        raise WeApiError(
            "رقم التليفون الأرضي لازم يبدأ بكود المحافظة (9 أو 10 أرقام، مثال: 0223456789 أو 034567890)",
            "bad_creds",
        )
    return digits


def mask_landline(landline: str) -> str:
    """Mask middle digits of a landline for safe UI display (e.g. `0223456789` -> `02****6789`)."""
    clean = (landline or "").strip()
    if not clean:
        return ""
    if len(clean) <= 6:
        return "*" * len(clean)
    return f"{clean[:2]}{'*' * (len(clean) - 6)}{clean[-4:]}"


def _cors_headers() -> dict[str, str]:
    return {
        "User-Agent": UA_CHROME,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
        "Origin": SITE_ORIGIN,
        "Referer": PORTAL_URL,
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
    }


def _api_headers(csrf_token: str | None = None, utoken: str | None = None) -> dict[str, str]:
    headers = _cors_headers()
    headers["channelid"] = "702"
    headers["isselfcare"] = "true"
    if csrf_token:
        headers["csrftoken"] = csrf_token
    if utoken:
        headers["u-token"] = utoken
    return headers


def _serialize_cookies(jar: requests.cookies.RequestsCookieJar) -> list[dict[str, Any]]:
    return [
        {
            "name": c.name,
            "value": c.value,
            "domain": c.domain,
            "path": c.path,
            "secure": c.secure,
            "expires": c.expires,
        }
        for c in jar
    ]


def _restore_cookies(session: requests.Session, items: list[dict[str, Any]] | None) -> None:
    for c in items or []:
        with contextlib.suppress(Exception):
            session.cookies.set(
                c["name"],
                c["value"],
                domain=c.get("domain") or "",
                path=c.get("path") or "/",
            )


def _ret_ok(v: dict[str, Any]) -> bool:
    return str((v.get("header") or {}).get("retCode", "")) == "0"


def _header_msg(v: dict[str, Any]) -> str:
    h = v.get("header") or {}
    for k in ("retMsg", "errorMsg", "description"):
        val = h.get(k)
        if val and str(val).strip():
            return str(val).strip()
    return f"رمز الخطأ {h.get('retCode', '?')}"


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _epoch_ms_to_iso_date(val: Any) -> str | None:
    ms = _to_float(val)
    if not ms or ms <= 0:
        return None
    try:
        dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).astimezone()
        if dt.year > 2090:
            return None
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return None


def _epoch_ms_to_readable(val: Any) -> str | None:
    ms = _to_float(val)
    if not ms or ms <= 0:
        return None
    try:
        dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).astimezone()
        if dt.year > 2090:
            return None
        return dt.strftime("%Y-%m-%d %I:%M %p")
    except Exception:
        return None


def _unit_to_gb(amount: float, unit_label: str) -> tuple[str, float]:
    """Convert WE CBS_MEASURE_UNIT values into GB while distinguishing data from voice/SMS."""
    u = (unit_label or "").strip().upper()
    if u in ("GB", "1109", ""):
        return "data", amount
    if u in ("MB", "1108"):
        return "data", amount / 1024.0
    if u in ("KB", "1107"):
        return "data", amount / (1024.0 * 1024.0)
    if u in ("BYTES", "BYTE", "1106"):
        return "data", amount / (1024.0 * 1024.0 * 1024.0)
    if u in ("TB", "1110"):
        return "data", amount * 1024.0
    return "other", amount


def _is_main_quota_detail(detail: dict[str, Any]) -> bool:
    origin = str(detail.get("originType") or "").lower()
    if origin:
        return "main quota" in origin or "main bundle" in origin
    return "_primary_" in str(detail.get("itemCode") or "").lower()


def parse_offerings_json(v: dict[str, Any]) -> dict[str, Any]:
    """Extract primary plan metadata, speed profile, VAT-exclusive renewal cost, and renewal dates."""
    lst = (v.get("body") or {}).get("offeringList") or []
    if not isinstance(lst, list) or not lst:
        return {}

    main = next((o for o in lst if o.get("main") is True or str(o.get("main")).lower() == "true"), None)
    main_id = str(main.get("mainOfferingId") or main.get("offerId") or "") if main else ""
    if not main_id:
        for o in lst:
            if o.get("mainOfferingId"):
                main_id = str(o["mainOfferingId"])
                break
    if not main and main_id:
        main = next((o for o in lst if str(o.get("offerId") or "") == main_id), None)
    if not main:
        main = lst[0]
        main_id = str(main.get("mainOfferingId") or main.get("offerId") or "")

    props = main.get("property") or []
    plan_down_mbps: float | None = None
    plan_up_mbps: float | None = None
    for p in props:
        pid = str(p.get("id") or "").upper()
        pval = _to_float(p.get("value"))
        if pid == "C_O_DOWNLOAD_RATE_NORMAL" and pval and pval > 0:
            plan_down_mbps = round(pval / 1024.0, 1)
        elif pid == "C_O_UPLOAD_RATE_NORMAL" and pval and pval > 0:
            plan_up_mbps = round(pval / 1024.0, 1)

    renewal_egp = 0.0
    for o in lst:
        is_main_or_addon = bool(o.get("main")) or bool(o.get("addOn"))
        renewable = o.get("renewable") is not False
        o_props = o.get("property") or []
        one_time = any(
            str(p.get("id") or "") == "C_O_One_Time_Quota" and str(p.get("value") or "").upper() == "Y"
            for p in o_props
        )
        price = _to_float(o.get("price"))
        if is_main_or_addon and renewable and not one_time and price and price > 0:
            renewal_egp += price / 10000.0

    renew_info = main.get("offeringRenewInfo") or {}
    renew_ms = main.get("renewalDate") or renew_info.get("offerRenewDate")
    sub_ms = main.get("subscriptionDate") or renew_info.get("offerSubscriptionDate")

    return {
        "main_offer_id": main_id,
        "offer_ar": (main.get("offerArName") or "").strip(),
        "offer_en": (main.get("offerEnName") or main.get("offeringName") or "").strip(),
        "plan_down_mbps": plan_down_mbps,
        "plan_up_mbps": plan_up_mbps,
        "renewal_egp": round(renewal_egp, 2) if renewal_egp > 0 else None,
        "remaining_days_hint": _to_float(main.get("remainingDaysForRenewal")),
        "renews_ms": _to_float(renew_ms),
        "subscribed_ms": _to_float(sub_ms),
    }


def parse_free_units_json(
    v: dict[str, Any],
    offer_meta: dict[str, Any] | None = None,
    balance_egp: float | None = None,
    owner_name: str = "",
) -> dict[str, Any]:
    """Parse WE `queryFreeUnit` response (supports 2026 `freeUnitBeanDetailList` and flat legacy layout)."""
    offer_meta = offer_meta or {}
    body = v.get("body")
    if not isinstance(body, list) or not body:
        raise WeApiError("سيرفر WE ما رجّعش بيانات باقة للخط ده.", "error")

    bundles: list[dict[str, Any]] = []

    for group in body:
        if not isinstance(group, dict):
            continue
        details = group.get("freeUnitBeanDetailList")
        if isinstance(details, list) and details:
            g_unit = str(group.get("measureUnit") or group.get("measureUnitName") or "")
            g_name = str(
                group.get("offeringName") or group.get("freeUnitTypeName") or group.get("freeUnitName") or ""
            ).strip()
            for det in details:
                if not isinstance(det, dict):
                    continue
                tot_raw = _to_float(det.get("initialAmount"))
                rem_raw = _to_float(det.get("currentAmount"))
                if tot_raw is None or rem_raw is None:
                    continue
                u_lbl = str(det.get("measureUnitName") or det.get("measureUnit") or det.get("unitName") or g_unit)
                kind, tot_gb = _unit_to_gb(tot_raw, u_lbl)
                _, rem_gb = _unit_to_gb(rem_raw, u_lbl)
                if kind != "data" or tot_gb <= 0:
                    continue
                is_main = _is_main_quota_detail(det)
                b_name = str(
                    det.get("offeringName")
                    or det.get("freeUnitTypeName")
                    or (det.get("originType") if not is_main else "")
                    or g_name
                    or ("الباقة الأساسية" if is_main or not bundles else "باقة إضافية")
                ).strip()
                used_gb = max(tot_gb - rem_gb, 0.0)
                bundles.append(
                    {
                        "name": b_name,
                        "is_main": is_main,
                        "total": round(tot_gb, 2),
                        "remain": round(rem_gb, 2),
                        "used": round(used_gb, 2),
                        "effective_ms": _to_float(det.get("effectiveTime")),
                        "expire_ms": _to_float(det.get("expireTime")),
                    }
                )
        else:
            tot_raw = _to_float(group.get("total"))
            rem_raw = _to_float(group.get("remain"))
            used_raw = _to_float(group.get("used"))
            if tot_raw is not None and (rem_raw is not None or used_raw is not None):
                rem_val = rem_raw if rem_raw is not None else max(tot_raw - (used_raw or 0.0), 0.0)
                used_val = used_raw if used_raw is not None else max(tot_raw - rem_val, 0.0)
                bundles.append(
                    {
                        "name": str(group.get("offerName") or group.get("offeringName") or "باقة WE").strip(),
                        "is_main": len(bundles) == 0,
                        "total": round(tot_raw, 2),
                        "remain": round(rem_val, 2),
                        "used": round(used_val, 2),
                        "effective_ms": _to_float(group.get("effectiveTime")),
                        "expire_ms": _to_float(group.get("expireTime")),
                    }
                )

    if not bundles:
        raise WeApiError("مفيش باقات إنترنت نشطة راجعة من WE.", "error")

    if not any(b["is_main"] for b in bundles):
        bundles[0]["is_main"] = True
    bundles.sort(key=lambda b: (not b["is_main"], -b["total"]))

    main_b = bundles[0]
    total_all = round(sum(b["total"] for b in bundles), 2)
    remain_all = round(sum(b["remain"] for b in bundles), 2)
    used_all = round(max(total_all - remain_all, 0.0), 2)
    used_pct = round(used_all / total_all * 100.0, 1) if total_all > 0 else 0.0

    expire_ms = main_b.get("expire_ms") or offer_meta.get("renews_ms")
    effective_ms = main_b.get("effective_ms") or offer_meta.get("subscribed_ms")
    expires_iso = _epoch_ms_to_iso_date(expire_ms)
    renewed_str = _epoch_ms_to_readable(effective_ms)

    days_left: float | None = None
    if expire_ms:
        days_left = round(max((expire_ms - time.time() * 1000.0) / 86_400_000.0, 0.0), 1)
    elif offer_meta.get("remaining_days_hint") is not None:
        days_left = float(offer_meta["remaining_days_hint"])

    daily_allowance = (
        round(remain_all / max(days_left, 1.0), 2) if days_left is not None and days_left > 0 else None
    )
    offer_display = offer_meta.get("offer_ar") or offer_meta.get("offer_en") or main_b["name"]

    return {
        "source": "we_api",
        "name": owner_name,
        "offer": offer_display,
        "offer_en": offer_meta.get("offer_en", ""),
        "plan_down_mbps": offer_meta.get("plan_down_mbps"),
        "plan_up_mbps": offer_meta.get("plan_up_mbps"),
        "renewal_egp": offer_meta.get("renewal_egp"),
        "balance": balance_egp,
        "total": total_all,
        "used": used_all,
        "remain": remain_all,
        "used_pct": used_pct,
        "renewed": renewed_str,
        "expires": expires_iso,
        "days_left": days_left,
        "daily_allowance": daily_allowance,
        "bundles": [
            {
                "name": b["name"],
                "is_main": b["is_main"],
                "total": b["total"],
                "used": b["used"],
                "remain": b["remain"],
                "expires": _epoch_ms_to_iso_date(b.get("expire_ms")),
            }
            for b in bundles
        ],
    }


def _extract_owner_name(body: dict[str, Any], landline: str) -> str:
    cust = body.get("customer") or {}
    for k in ("custName", "customerName", "name"):
        val = cust.get(k)
        if val and str(val).strip() and re.sub(r"\D+", "", str(val)) != landline:
            return str(val).strip()
    parts = [str(body.get(k) or "").strip() for k in ("firstName", "middleName", "lastName")]
    joined = " ".join(p for p in parts if p)
    if joined:
        return joined
    for k in ("custName", "customerName", "acctName", "accountName", "subscriberName"):
        val = body.get(k)
        if val and str(val).strip() and re.sub(r"\D+", "", str(val)) != landline:
            return str(val).strip()
    return ""


class WeClient:
    """Manage official WE E-Channel session with encrypted cookie/token persistence and human CAPTCHA."""

    def __init__(
        self,
        data_dir: str | Path | None = None,
        quota_store: QuotaStore | None = None,
        usage_tracker: UsageTracker | None = None,
    ) -> None:
        self.data_dir = data_dir
        self._paths = data_paths(data_dir)
        self.quota_store = quota_store
        self.usage_tracker = usage_tracker
        self.lock = threading.Lock()
        self.pending: dict[str, Any] | None = None
        self.auth_status: dict[str, Any] = {"state": "idle", "message": "", "captcha_image": None}

    @property
    def session_file(self) -> Path:
        return self._paths["session"]

    @property
    def quota_file(self) -> Path:
        return self._paths["quota"]

    def status(self) -> dict[str, Any]:
        with self.lock:
            st = dict(self.auth_status)
        sess = load_encrypted_json(self.session_file)
        raw_landline = str((sess or {}).get("landline") or "")
        masked = mask_landline(raw_landline)
        st["has_saved_session"] = bool(raw_landline)
        st["saved_landline"] = masked
        st["masked_landline"] = masked
        st["has_cookies"] = bool(sess and sess.get("csrf_token") and sess.get("cookies"))
        return st

    def set_status(self, state: str, message: str = "", captcha_image: str | None = None) -> None:
        with self.lock:
            self.auth_status = {"state": state, "message": message, "captcha_image": captcha_image}

    def _post_json(
        self,
        s: requests.Session,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            r = s.post(url, headers=headers, json=payload, timeout=25)
        except requests.RequestException as e:
            raise WeApiError(f"تعذّر الاتصال بسيرفر WE — تأكد من الإنترنت ({e})", "network") from e
        try:
            return r.json()
        except Exception as e:
            raise WeApiError(f"رد غير متوقع من WE (HTTP {r.status_code})", "error") from e

    def _warm_and_captcha(self, s: requests.Session, landline: str) -> dict[str, Any]:
        with contextlib.suppress(Exception):
            s.get(PORTAL_URL, headers={"User-Agent": UA_CHROME}, timeout=15)
        with contextlib.suppress(Exception):
            s.post(f"{API_BASE}/v1/common/querySysParams", headers=_api_headers(), json={}, timeout=15)

        cap = self._post_json(
            s,
            CAPTCHA_URL,
            _cors_headers(),
            {"merchantName": "E-Care", "serviceName": "Login", "identifier": landline},
        )
        status = str(cap.get("status") or "").lower()
        token = str(cap.get("token") or "")
        if status == "blocked" or not token:
            raise WeApiError(
                "WE أوقفت محاولات الدخول مؤقتاً بسبب محاولات كثيرة — استنّى شوية وحاول تاني.",
                "blocked",
            )
        need_human = bool(cap.get("requireInteraction"))
        img = cap.get("captcha") if need_human else None
        if img and not str(img).startswith("data:image"):
            img = f"data:image/jpeg;base64,{img}"
        return {"token": token, "need_human": need_human, "image": img}

    def _authenticate(
        self,
        s: requests.Session,
        landline: str,
        password: str,
        cap_token: str,
        img_code: str | None = None,
    ) -> dict[str, Any]:
        fbb_id = "FBB" + landline[1:]
        payload: dict[str, Any] = {
            "acctId": fbb_id,
            "password": password,
            "appLocale": "en-US",
            "isSelfcare": "Y",
            "isMobile": "N",
            "imgCacheKey": cap_token,
        }
        if img_code:
            payload["imgCode"] = img_code.strip()

        v = self._post_json(s, f"{API_BASE}/v1/auth/userAuthenticate", _api_headers(), payload)
        if not _ret_ok(v):
            err_no = str((v.get("header") or {}).get("errorNo") or "")
            if err_no == "60301023110815001":
                raise WeApiError("رقم الأرضي أو كلمة السر غير صحيحة — تأكد من البيانات.", "bad_creds")
            if err_no == "60301023110815002":
                raise WeApiError("وصلت للحد الأقصى لمحاولات الدخول الخاطئة — استنّى شوية وحاول تاني.", "blocked")
            if err_no == "60301024031920530":
                raise WeApiError("رقم الأرضي غير مسجل — تأكد إنك كاتب كود المحافظة صح.", "bad_creds")
            if err_no == "60301024031920531":
                raise WeApiError("حالة الخط غير نشطة على WE.", "error")
            if err_no == "60301025072100004":
                raise WeApiError("رمز التحقق غير صحيح أو منتهي — جرّب تاني.", "captcha_wrong")

            msg = _header_msg(v)
            low = msg.lower()
            if any(w in low for w in ("maximum number", "too many", "try again after", "الحد الأقصى")):
                raise WeApiError(f"WE قفلت المحاولات مؤقتاً ({msg}) — جرّب بعد ساعة.", "blocked")
            if any(
                w in low
                for w in ("captcha", "verification code", "verify code", "image code", "imgcode", "check code")
            ):
                raise WeApiError("رمز التحقق غلط — اكتب الرمز اللي في الصورة الجديدة.", "captcha_wrong")
            if any(w in low for w in ("password", "incorrect", "invalid", "wrong", "not exist", "does not match")):
                raise WeApiError(f"رقم الأرضي أو كلمة السر غلط ({msg}).", "bad_creds")
            raise WeApiError(f"فشل الدخول من WE: {msg}", "error")

        body = v.get("body") or {}
        csrf_token = str(body.get("token") or "")
        sub_id = str((body.get("subscriber") or {}).get("subscriberId") or "")
        acct_id = str((body.get("account") or {}).get("acctId") or "")
        if not csrf_token or not sub_id:
            raise WeApiError("سيرفر WE ما رجّعش بيانات الجلسة كاملة.", "error")

        return {
            "landline": landline,
            "password": password,
            "fbb_id": fbb_id,
            "csrf_token": csrf_token,
            "utoken": str(body.get("utoken") or body.get("uToken") or ""),
            "subscriber_id": sub_id,
            "account_id": acct_id,
            "owner_name": _extract_owner_name(body, landline),
            "cookies": _serialize_cookies(s.cookies),
            "saved_at": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
        }

    def _fetch_with_session(self, s: requests.Session, sess: dict[str, Any]) -> dict[str, Any]:
        headers = _api_headers(sess.get("csrf_token"), None)

        balance_egp: float | None = None
        if sess.get("account_id"):
            with contextlib.suppress(Exception):
                bv = self._post_json(
                    s,
                    f"{API_BASE}/cbs/ar/queryBalance",
                    headers,
                    {"acctId": sess["account_id"]},
                )
                if _ret_ok(bv):
                    b_list = (bv.get("body") or {}).get("balanceInfo") or []
                    if b_list:
                        amt = _to_float(b_list[0].get("totalAmount"))
                        if amt is not None:
                            balance_egp = round(amt / 10000.0, 2)

        offers_v = self._post_json(
            s,
            f"{API_BASE}/cz/v1/auth/getSubscribedOfferings",
            headers,
            {"msisdn": sess["fbb_id"], "numberServiceType": "FBB", "groupId": ""},
        )
        if not _ret_ok(offers_v):
            raise WeApiError(_header_msg(offers_v), "session_expired")
        offer_meta = parse_offerings_json(offers_v)
        if not offer_meta.get("main_offer_id"):
            raise WeApiError("تعذّر تحديد الباقة الأساسية للخط.", "error")

        units_v = self._post_json(
            s,
            f"{API_BASE}/cz/cbs/bb/queryFreeUnit",
            headers,
            {"subscriberId": sess["subscriber_id"], "mainOfferId": offer_meta["main_offer_id"]},
        )
        if not _ret_ok(units_v):
            raise WeApiError(_header_msg(units_v), "session_expired")

        sess["cookies"] = _serialize_cookies(s.cookies)
        sess["last_ok_at"] = datetime.now().strftime("%Y-%m-%d %I:%M %p")
        save_encrypted_json(self.session_file, sess)

        return parse_free_units_json(units_v, offer_meta, balance_egp, sess.get("owner_name", ""))

    def _commit_quota(self, parsed: dict[str, Any]) -> dict[str, Any] | None:
        now_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")
        rec = dict(parsed)
        rec["synced_at"] = now_str
        rec["pc_bytes_at_sync"] = self.usage_tracker.pc_total() if self.usage_tracker else 0
        if self.usage_tracker:
            self.usage_tracker.record_line(float(parsed["used"]), is_manual=False)
        if self.quota_store:
            return self.quota_store.save_record(rec).get("quota")
        return rec

    def login_begin(self, landline: str, password: str) -> dict[str, Any]:
        """Initiate login; returns human-visible CAPTCHA image when `requireInteraction=true`."""
        raw_ll = (landline or "").strip()
        if "*" in raw_ll:
            saved = load_encrypted_json(self.session_file)
            if saved and mask_landline(str(saved.get("landline") or "")) == raw_ll:
                raw_ll = str(saved["landline"])
        clean_ll = normalize_landline(raw_ll)
        pwd = str(password or "")
        if not pwd:
            raise WeApiError("اكتب كلمة السر بتاعة حساب my.te.eg.", "bad_creds")

        s = requests.Session()
        cap = self._warm_and_captcha(s, clean_ll)
        if cap["need_human"] and cap["image"]:
            with self.lock:
                self.pending = {"session": s, "landline": clean_ll, "password": pwd, "token": cap["token"]}
            self.set_status(
                "need_captcha",
                "WE طلبت رمز التحقق — اكتب الحروف/الأرقام اللي في الصورة.",
                cap["image"],
            )
            return {"ok": False, "need_captcha": True, "captcha_image": cap["image"]}

        sess = self._authenticate(s, clean_ll, pwd, cap["token"], None)
        save_encrypted_json(self.session_file, sess)
        parsed = self._fetch_with_session(s, sess)
        committed = self._commit_quota(parsed)
        with self.lock:
            self.pending = None
        self.set_status("ok", "تم تسجيل الدخول وحفظ الكوكيز والجلسة بنجاح ✅")
        return {"ok": True, "quota": committed}

    def login_submit_captcha(self, code: str) -> dict[str, Any]:
        """Submit human-entered CAPTCHA code for the pending login session."""
        with self.lock:
            p = self.pending
        if not p:
            return self.refresh_saved(allow_captcha_prompt=True)

        clean_code = str(code or "").strip()
        if not clean_code:
            raise WeApiError("اكتب رمز التحقق الظاهر في الصورة.", "captcha_wrong")

        try:
            sess = self._authenticate(p["session"], p["landline"], p["password"], p["token"], clean_code)
        except WeApiError as e:
            if e.kind == "captcha_wrong":
                cap = self._warm_and_captcha(p["session"], p["landline"])
                if cap["need_human"] and cap["image"]:
                    with self.lock:
                        p["token"] = cap["token"]
                    self.set_status("need_captcha", str(e), cap["image"])
                    return {
                        "ok": False,
                        "need_captcha": True,
                        "captcha_image": cap["image"],
                        "error": str(e),
                    }
            raise

        save_encrypted_json(self.session_file, sess)
        parsed = self._fetch_with_session(p["session"], sess)
        committed = self._commit_quota(parsed)
        with self.lock:
            self.pending = None
        self.set_status("ok", "تم تسجيل الدخول وحفظ الجلسة بنجاح ✅")
        return {"ok": True, "quota": committed}

    def reload_captcha(self) -> dict[str, Any]:
        """Request a fresh CAPTCHA image from WE when the user clicks reload."""
        with self.lock:
            p = self.pending
        if not p:
            sess = load_encrypted_json(self.session_file)
            if not sess or not sess.get("landline") or not sess.get("password"):
                raise WeApiError("سجّل دخولك برقم الأرضي وكلمة السر الأول.", "bad_creds")
            return self.login_begin(str(sess["landline"]), str(sess["password"]))

        cap = self._warm_and_captcha(p["session"], p["landline"])
        with self.lock:
            p["token"] = cap["token"]
        if not cap["need_human"] or not cap["image"]:
            sess = self._authenticate(p["session"], p["landline"], p["password"], cap["token"], None)
            save_encrypted_json(self.session_file, sess)
            parsed = self._fetch_with_session(p["session"], sess)
            committed = self._commit_quota(parsed)
            with self.lock:
                self.pending = None
            self.set_status("ok", "تم تسجيل الدخول وحفظ الجلسة بنجاح ✅")
            return {"ok": True, "quota": committed}

        self.set_status("need_captcha", "تم تحديث صورة رمز التحقق.", cap["image"])
        return {"ok": False, "need_captcha": True, "captcha_image": cap["image"]}

    def refresh_saved(self, allow_captcha_prompt: bool = True) -> dict[str, Any]:
        """Refresh quota using saved cookies/token, falling back to saved credentials or human CAPTCHA."""
        sess = load_encrypted_json(self.session_file)
        if not sess or not sess.get("landline"):
            return {"ok": False, "need_login": True, "error": "مفيش حساب مسجّل لسه."}

        if sess.get("csrf_token") and sess.get("subscriber_id"):
            s = requests.Session()
            _restore_cookies(s, sess.get("cookies"))
            try:
                parsed = self._fetch_with_session(s, sess)
                committed = self._commit_quota(parsed)
                self.set_status("ok", "متصل بجلسة WE المحفوظة ✅")
                return {"ok": True, "reused_session": True, "quota": committed}
            except WeApiError as e:
                if e.kind == "network":
                    self.set_status("error", str(e))
                    return {"ok": False, "error": str(e)}

        if not sess.get("password"):
            self.set_status("need_login", "انتهت الجلسة — سجّل دخولك تاني.")
            return {"ok": False, "need_login": True, "error": "انتهت الجلسة."}

        try:
            s2 = requests.Session()
            cap = self._warm_and_captcha(s2, str(sess["landline"]))
            if cap["need_human"] and cap["image"]:
                with self.lock:
                    self.pending = {
                        "session": s2,
                        "landline": str(sess["landline"]),
                        "password": str(sess["password"]),
                        "token": cap["token"],
                    }
                self.set_status(
                    "need_captcha",
                    "انتهت جلسة WE وطلبت رمز تحقق — اكتب الرمز اللي في الصورة لتجديد الجلسة.",
                    cap["image"],
                )
                return {
                    "ok": False,
                    "need_captcha": True,
                    "captcha_image": cap["image"] if allow_captcha_prompt else None,
                }

            fresh = self._authenticate(
                s2,
                str(sess["landline"]),
                str(sess["password"]),
                cap["token"],
                None,
            )
            save_encrypted_json(self.session_file, fresh)
            parsed = self._fetch_with_session(s2, fresh)
            committed = self._commit_quota(parsed)
            self.set_status("ok", "تم تجديد الجلسة وتحديث الباقة تلقائياً ✅")
            return {"ok": True, "reused_session": False, "quota": committed}
        except WeApiError as e:
            self.set_status(e.kind, str(e))
            return {"ok": False, "error": str(e), "kind": e.kind}

    def logout(self) -> None:
        with self.lock:
            self.pending = None
        for f in (self.session_file, self.quota_file):
            if f.exists():
                with contextlib.suppress(OSError):
                    f.unlink()
        self.set_status("idle", "")
