// Synchronous, injectable workflow: used by real k6 and isolated behavioral tests.
export function runPurchase(customer, io) {
  const started = io.now(); let sleepMs = 0, purchased = false, correct = true;
  let failure = null; const failures = [];
  function verify(step, ok, reason, fatal = true) {
    io.observe(step, Boolean(ok), reason);
    if (!ok) {
      correct = false; failures.push({step, reason});
      if (fatal) { const error = new Error(reason); error.step = step; throw error; }
    }
  }
  function request(step, method, path, payload, token) {
    const r = io.request(step, method, path, payload, token);
    verify(step, r.status === 200, r.status === 403 ? 'forbidden_or_lockout' : 'http_status');
    let body;
    try { body = JSON.parse(r.body); }
    catch (_) { verify(step, false, 'malformed_json'); }
    verify(step, body !== null && typeof body === 'object', 'invalid_body');
    return body;
  }
  function pause(seconds) { const before = io.now(); io.pause(seconds); sleepMs += io.now()-before; }
  try {
    const registered = request('register','POST','/api/register',{name:customer.name,email:customer.email,password:customer.password});
    verify('register', Number.isInteger(registered.id) && registered.id > 0, 'missing_user_id');
    pause(.5);
    const login = request('login','POST','/api/login',{email:customer.email,password:customer.password});
    verify('login', typeof login.token==='string' && login.token.trim().length>0, 'missing_token');
    verify('login', login.user && login.user.id===registered.id && login.user.email===customer.email, 'wrong_user');
    const token=login.token; pause(.5);
    const categories=request('categories','GET','/api/categories');
    verify('categories', Array.isArray(categories) && categories.length>0, 'empty_categories');
    const listing=request('products','GET','/api/products');
    verify('products', Array.isArray(listing) && listing.some(p=>p.id===Number(customer.product_id)), 'product_not_listed');
    pause(1);
    const product=request('product_detail','GET',`/api/products/${Number(customer.product_id)}`);
    verify('product_detail', product.id===Number(customer.product_id) && typeof product.name==='string' && product.name.length>0, 'wrong_product');
    const price=Number(product.price);
    verify('product_detail', product.price!==null && product.price!=='' && Number.isFinite(price) && price>0, 'invalid_price');
    verify('product_detail', categories.some(c=>c.id===product.category_id), 'unknown_category');
    pause(1);
    const item={id:product.id,name:product.name,price,quantity:Number(customer.quantity)};
    const cartAdded=request('cart_add','POST','/api/cart',item,token);
    verify('cart_add', cartAdded.message==='Added to cart', 'add_not_confirmed');
    const cart=request('cart_before','GET','/api/cart',undefined,token);
    verify('cart_before', Array.isArray(cart) && cart.length===1 && cart[0].id===item.id && cart[0].quantity===1 && Number(cart[0].price)===price, 'wrong_cart');
    pause(1);
    const checkout=request('checkout','POST','/api/checkout',{items:[item],total_amount:price,shipping_address:customer.shipping_address},token);
    verify('checkout', Number.isInteger(checkout.orderId) && checkout.orderId>0, 'missing_order_id');
    const orders=request('order_history','GET','/api/orders/my-orders',undefined,token);
    verify('order_history', Array.isArray(orders), 'invalid_history');
    verify('order_history', orders.every(o=>o.user_id===registered.id), 'foreign_user_order');
    const order=orders.find(o=>o.id===checkout.orderId);
    verify('order_history', order && order.total_amount!==null && Number(order.total_amount)===price && order.status==='pending' && order.shipping_address===customer.shipping_address, 'order_mismatch');
    purchased=true;
    const cleared=request('cart_after','GET','/api/cart',undefined,token);
    verify('cart_after', Array.isArray(cleared) && cleared.length===0, 'cart_not_cleared', false);
  } catch (error) {
    failure={step:error.step || 'script',reason:error.step ? error.message : 'script_exception'};
    if (!error.step) { correct=false; failures.push(failure); io.observe('script',false,'script_exception'); }
  }
  const duration=Math.max(0,io.now()-started);
  return {purchased,correct:correct && purchased,failure,failures,durationMs:duration,activeDurationMs:Math.max(0,duration-sleepMs)};
}
