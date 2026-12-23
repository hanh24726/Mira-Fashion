const zone = "Asia/Ho_Chi_Minh";
function instant(value) {
  if (value instanceof Date) return value;
  if (!value) return null;
  const s=String(value).replace(" ","T");
  return new Date(/[zZ]$|[+-]\d{2}:?\d{2}$/.test(s) ? s : s+"Z");
}
function parts(value) {
  const d=instant(value);
  if (!d || Number.isNaN(d.getTime())) return null;
  return Object.fromEntries(new Intl.DateTimeFormat("en-GB",{
    timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit",
    hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"
  }).formatToParts(d).map(p=>[p.type,p.value]));
}
export function vnDate(value) {
  const p=parts(value); return p ? p.day+"/"+p.month+"/"+p.year : "—";
}
export function vnDateTime(value) {
  const p=parts(value); return p ? p.hour+":"+p.minute+":"+p.second+" "+p.day+"/"+p.month+"/"+p.year : "—";
}
export function vnDateKey(value=new Date()) {
  const p=parts(value); return p ? p.year+"-"+p.month+"-"+p.day : "";
}
export function vnInput(value) {
  const p=parts(value); return p ? p.year+"-"+p.month+"-"+p.day+"T"+p.hour+":"+p.minute : "";
}
export function vnInputToUtc(value) {
  return new Date(value+"+07:00").toISOString();
}
export function utcMillis(value) {
  return instant(value)?.getTime() ?? NaN;
}
