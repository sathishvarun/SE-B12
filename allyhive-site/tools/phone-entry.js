import { parsePhoneNumberFromString, AsYouType } from "libphonenumber-js/mobile";
// returns { ok, e164, kind } for a number typed with the chosen country
window.__ALLYHIVE_PHONE = {
  check(number, country) {
    const p = parsePhoneNumberFromString(String(number || ""), country);
    if (!p) return { ok: false };
    return { ok: p.isValid(), e164: p.number, country: p.country, possible: p.isPossible() };
  },
  format(number, country) { try { return new AsYouType(country).input(number); } catch (e) { return number; } },
};
