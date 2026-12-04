.pragma library
// The one-time code in a message ("Your code is 482913", "482913 is your
// verification code", "OTP: 4829"), for a "Copy" button on its notification.
// A code is 4-8 digits (a space or dash may split it: "482 913") standing next
// to a word that says it is a code; a bare number is not one - phone numbers,
// amounts, dates and order numbers stay plain text.

var WORDS = "(?:code|otp|one[- ]time|passcode|password|pin|verification|verify|security|login|sign[- ]in|2fa|कोड|ओटीपी)";
var DIGITS = "(\\d{3,4}[ -]?\\d{2,4}|\\d{4,8})";

function clean(d) { return d.replace(/[ -]/g, ""); }
function ok(d) { return d.length >= 4 && d.length <= 8; }

function find(text) {
    var t = String(text || "");
    if (!t) return "";
    // the word first: "code is 482913", "OTP: 4829", "verification code 482 913"
    var after = new RegExp(WORDS + "[^0-9\\n]{0,24}?" + DIGITS + "(?![0-9])", "i").exec(t);
    if (after && ok(clean(after[1]))) return clean(after[1]);
    // the number first: "482913 is your code", "4829 is your OTP"
    var before = new RegExp("(?:^|[^0-9])" + DIGITS + "[^0-9\\n]{0,24}?" + WORDS, "i").exec(t);
    if (before && ok(clean(before[1]))) return clean(before[1]);
    return "";
}
