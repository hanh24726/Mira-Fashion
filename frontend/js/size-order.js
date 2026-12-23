const ranks=new Map(["XXXS","XXS","XS","S","M","L","XL","XXL","XXXL"].map((s,i)=>[s,i]));
function rank(value) {
  const s=String(value).trim().toUpperCase();
  if (ranks.has(s)) return [0,ranks.get(s)];
  const x=s.match(/^(\d+)XL$/);
  if (x) return [0,4+Number(x[1])];
  if (/^X{2,}L$/.test(s)) return [0,4+s.length-1];
  if (/^\d+(\.\d+)?$/.test(s)) return [1,Number(s)];
  return [2,0];
}
export function sortSizes(values=[]) {
  return [...values].sort((a,b)=>{
    const x=rank(a),y=rank(b);
    return x[0]-y[0] || x[1]-y[1] || String(a).localeCompare(String(b),"vi",{numeric:true});
  });
}
