"""Stricter checks for names, emails and phone numbers (the website runs the same rules in agent.js).

Email:  proper format, no throw-away/disposable or dummy domains, common typos caught (gmial.com -> gmail.com),
        and the domain must really receive email (MX record lookup; skipped if DNS itself is unreachable).
Phone:  checked against the chosen country's real numbering rules (Google libphonenumber), must be a mobile,
        and not a dummy like 9999999999 or 9876543210.
"""
from __future__ import annotations

import re
from typing import Optional, Tuple

EMAIL_RE = re.compile(r"^(?!\.)(?!.*\.\.)[A-Za-z0-9._%+'-]{1,64}(?<!\.)@(?=.{4,190}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$")
NAME_RE = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ .'ஂ-்-])*$", re.UNICODE)    # letters in any script (Tamil marks too)

DISPOSABLE = {
    "mailinator.com", "guerrillamail.com", "guerrillamail.info", "sharklasers.com", "10minutemail.com", "10minutemail.net",
    "tempmail.com", "temp-mail.org", "temp-mail.io", "tempmail.net", "tempmailo.com", "throwawaymail.com", "yopmail.com",
    "yopmail.net", "getnada.com", "nada.email", "dispostable.com", "maildrop.cc", "mintemail.com", "trashmail.com",
    "fakeinbox.com", "mohmal.com", "emailondeck.com", "mailnesia.com", "moakt.com", "tmail.ws", "spamgourmet.com",
    "mail.tm", "mailpoof.com", "burnermail.io", "inboxkitten.com", "tempinbox.com", "discard.email", "fakemail.net",
}
DUMMY_DOMAINS = {"example.com", "example.in", "example.org", "test.com", "test.in", "abc.com", "xyz.com", "domain.com",
                 "email.test", "sample.com", "demo.com", "asdf.com", "qwerty.com", "none.com", "noemail.com"}
TYPOS = {
    "gmial.com": "gmail.com", "gmai.com": "gmail.com", "gamil.com": "gmail.com", "gmal.com": "gmail.com", "gmail.co": "gmail.com",
    "gmail.con": "gmail.com", "gmail.cm": "gmail.com", "gmail.om": "gmail.com", "gmail.in": "gmail.com", "gnail.com": "gmail.com",
    "gmaill.com": "gmail.com", "gmail.comm": "gmail.com", "gmali.com": "gmail.com", "gemail.com": "gmail.com",
    "yaho.com": "yahoo.com", "yahoo.co": "yahoo.com", "yahooo.com": "yahoo.com", "yahoo.con": "yahoo.com", "yhoo.com": "yahoo.com",
    "yahoo.co.i": "yahoo.co.in", "hotmial.com": "hotmail.com", "hotmai.com": "hotmail.com", "hotmail.co": "hotmail.com",
    "outlok.com": "outlook.com", "outlook.co": "outlook.com", "outllok.com": "outlook.com", "rediffmial.com": "rediffmail.com",
    "rediff.com": "rediffmail.com", "icloud.co": "icloud.com", "iclod.com": "icloud.com",
}
DUMMY_LOCAL = {"test", "testing", "asdf", "qwerty", "abc", "xyz", "none", "na", "noemail", "no", "fake", "dummy", "sample"}


def email_problem(email: str, check_dns: bool = True) -> Optional[str]:
    """None when the email looks real; otherwise a message the visitor can act on."""
    e = (email or "").strip()
    if not EMAIL_RE.match(e):
        return "Please enter a valid email address, like name@gmail.com."
    local, domain = e.rsplit("@", 1)
    domain = domain.lower()
    if domain in TYPOS:
        return f"Did you mean {local}@{TYPOS[domain]}? Please check the spelling."
    if domain in DISPOSABLE:
        return "Please use your regular email address, not a temporary one."
    if domain in DUMMY_DOMAINS or (local.lower() in DUMMY_LOCAL and domain.split(".")[0] in ("gmail", "yahoo", "hotmail", "outlook")):
        return "Please enter your real email address so we can send your confirmation."
    if check_dns and not domain_accepts_mail(domain):
        return f"We couldn't find an email service at {domain}. Please check the address."
    return None


def domain_accepts_mail(domain: str) -> bool:
    """True if the domain has MX (or at least an A) record. If DNS can't be reached at all, give the benefit of the doubt."""
    try:
        import dns.exception
        import dns.resolver
    except ImportError:
        return True
    r = dns.resolver.Resolver()
    r.lifetime = r.timeout = 3.0
    try:
        return bool(r.resolve(domain, "MX"))
    except (dns.resolver.NXDOMAIN,):
        return False
    except dns.resolver.NoAnswer:
        try:
            return bool(r.resolve(domain, "A"))
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return False
        except dns.exception.DNSException:
            return True
    except dns.exception.DNSException:            # timeout or no DNS: don't punish the visitor
        return True


DUMMY_NUMBERS = {"9876543210", "6789012345", "9123456789", "9012345678", "8765432109", "7890123456", "1234567890", "0123456789"}


def phone_problem(phone: str, country: str = "IN") -> Tuple[Optional[str], str]:
    """Mobile/WhatsApp number typed for the chosen country code (a number starting with + may use any code).
    Returns (problem or None, number in international form, e.g. +919443218765)."""
    import phonenumbers
    raw = (phone or "").strip()
    if not raw or re.search(r"[^\d\s\-().+]", raw) or "+" in raw[1:]:
        return "Please enter your mobile number using digits only.", raw
    try:
        num = phonenumbers.parse(raw, (country or "IN").upper())
    except phonenumbers.NumberParseException:
        return "Please check your mobile number and the country code.", raw
    nat = str(num.national_number)
    where = phonenumbers.region_code_for_number(num) or ("" if raw.startswith("+") else country)
    if where == "IN" and len(nat) == 10 and nat[0] not in "6789":
        return "Indian mobile numbers start with 6, 7, 8 or 9. Please check the number.", raw
    if not phonenumbers.is_valid_number(num):
        if where == "IN" and len(nat) == 10 and nat[0] not in "6789":
            return "Indian mobile numbers start with 6, 7, 8 or 9. Please check the number.", raw
        if where == "IN":
            return "Please enter a 10-digit mobile number, like 94432 18765.", raw
        return "This number doesn't look right for the country code you chose. Please check both.", raw
    if phonenumbers.number_type(num) not in (phonenumbers.PhoneNumberType.MOBILE, phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE):
        return "Please enter a mobile number (we reply on WhatsApp or by call).", raw
    if len(set(nat)) <= 2 or nat[-10:] in DUMMY_NUMBERS or re.fullmatch(r"(\d{2})\1{3,}\d{0,1}|(\d{5})\2", nat):
        return "Please enter your real mobile number so we can call you back.", raw
    return None, phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)


def name_problem(name: str, required: bool = True) -> Optional[str]:
    n = (name or "").strip()
    if not n:
        return "Please enter your first name." if required else None
    if len(n) < 2 and required:
        return "Please enter your full first name."
    if not NAME_RE.match(n) or len(n) > 60:
        return "Please use letters only in your name."
    if re.fullmatch(r"(?i)(test|asdf|qwerty|abc|xyz|fake|dummy|na|none)", n):
        return "Please enter your real name."
    return None
