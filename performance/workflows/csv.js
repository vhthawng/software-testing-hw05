// RFC 4180 fields, including quoted delimiters/newlines and escaped quotes.
export function parseCustomers(text) {
  const rows = []; let row = [], field = '', quoted = false, closed = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else { quoted = false; closed = true; } }
      else field += c;
    } else if (c === '"') {
      if (field || closed) throw new Error('Invalid quote in CSV');
      quoted = true;
    } else if (c === ',' || c === '\n' || c === '\r') {
      row.push(field); field = ''; closed = false;
      if (c !== ',') {
        if (c === '\r' && text[i + 1] === '\n') i++;
        if (row.some(v => v !== '')) rows.push(row);
        row = [];
      }
    } else { if (closed) throw new Error('Characters after closing CSV quote'); field += c; }
  }
  if (quoted) throw new Error('Unterminated CSV field');
  if (row.length || field || closed) { row.push(field); rows.push(row); }
  const headers = ['row_id','name','email','password','shipping_address','product_id','quantity'];
  if (!rows.length || rows.shift().join(',').replace(/^\uFEFF/,'') !== headers.join(',')) throw new Error('Invalid customer header');
  const emails = new Set();
  const data = rows.map((r, i) => {
    if (r.length !== headers.length || r.some(v => !v.trim())) throw new Error(`Malformed CSV row ${i+2}`);
    const item = Object.fromEntries(headers.map((h,j) => [h,r[j]]));
    if (Number(item.row_id) !== i+1 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(item.email) || emails.has(item.email)) throw new Error('Invalid index/email or duplicate customer');
    if (item.password.length < 8 || !['[A-Z]','[a-z]','[0-9]','[@$!%*?&]'].every(p => new RegExp(p).test(item.password))) throw new Error('Invalid password');
    if (![1,2,3,4,5].includes(Number(item.product_id)) || Number(item.quantity)!==1) throw new Error('Invalid product/quantity');
    emails.add(item.email); return item;
  });
  if (!data.length) throw new Error('Empty customer data');
  return data;
}

export function customerAt(data, index) {
  if (!Number.isInteger(index) || index < 0 || index >= data.length) throw new Error('dataset_exhausted');
  return data[index]; // Never recycle rows using modulo.
}
