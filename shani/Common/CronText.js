.pragma library
// A cron schedule in plain words ("Weekdays at 09:00"), and the common ones as
// choices, so a scheduled job is set up with a click (Services > Scheduled).
// The words come back as keys the caller passes through Tr.t.

// each its own literal, so the translation template has them (cron: 0 and 7 are Sunday)
var DAYS_AT = ["Sundays at %1", "Mondays at %1", "Tuesdays at %1", "Wednesdays at %1", "Thursdays at %1", "Fridays at %1", "Saturdays at %1", "Sundays at %1"];

// [label, schedule]: the choices offered, in order
var CHOICES = [
    ["Every 15 minutes", "*/15 * * * *"],
    ["Every hour", "0 * * * *"],
    ["Every day at 09:00", "0 9 * * *"],
    ["Weekdays at 09:00", "0 9 * * 1-5"],
    ["Mondays at 09:00", "0 9 * * 1"],
    ["When the computer starts", "@reboot"]
];

function pad(n) { return (n < 10 ? "0" : "") + n; }
function num(s) { return /^\d+$/.test(s) ? parseInt(s, 10) : -1; }

// { key, args }: the words for a schedule, or key "" when it is not one this
// knows how to say (shown as typed)
function describe(expr) {
    var e = String(expr || "").trim();
    if (e === "") return { key: "", args: [] };
    var words = { "@reboot": "When the computer starts", "@hourly": "Every hour", "@daily": "Every day at %1",
                  "@midnight": "Every day at %1", "@weekly": "Sundays at %1", "@monthly": "On day %1 of every month at %2" };
    if (e === "@daily" || e === "@midnight") return { key: words[e], args: ["00:00"] };
    if (e === "@weekly") return { key: words[e], args: ["00:00"] };
    if (e === "@monthly") return { key: words[e], args: ["1", "00:00"] };
    if (words[e]) return { key: words[e], args: [] };
    var f = e.split(/\s+/);
    if (f.length !== 5) return { key: "", args: [] };
    var m = f[0], h = f[1], dom = f[2], mon = f[3], dow = f[4];
    var every = /^\*\/(\d+)$/.exec(m);
    if (every && h === "*" && dom === "*" && mon === "*" && dow === "*")
        return { key: "Every %1 minutes", args: [every[1]] };
    if (m === "*" && h === "*" && dom === "*" && mon === "*" && dow === "*")
        return { key: "Every minute", args: [] };
    if (num(m) >= 0 && h === "*" && dom === "*" && mon === "*" && dow === "*")
        return num(m) === 0 ? { key: "Every hour", args: [] } : { key: "Every hour at %1 minutes past", args: [String(num(m))] };
    if (num(m) < 0 || num(h) < 0 || mon !== "*") return { key: "", args: [] };
    var at = pad(num(h)) + ":" + pad(num(m));
    if (dom === "*" && dow === "*") return { key: "Every day at %1", args: [at] };
    if (dom === "*" && dow === "1-5") return { key: "Weekdays at %1", args: [at] };
    if (dom === "*" && (dow === "0,6" || dow === "6,0")) return { key: "Weekends at %1", args: [at] };
    if (dom === "*" && num(dow) >= 0 && num(dow) <= 7) return { key: DAYS_AT[num(dow)], args: [at] };
    if (num(dom) >= 1 && dow === "*") return { key: "On day %1 of every month at %2", args: [String(num(dom)), at] };
    return { key: "", args: [] };
}
