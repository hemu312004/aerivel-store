"use strict";
const get=id=>document.getElementById(id);
const money=cents=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(cents/100);
let session={authenticated:false},cart={items:[],total_cents:0,count:0},wishlist=[],products=[],category="",savedOnly=false,authMode="login",busy=false,requestVersion=0,pendingAction=null,checkoutKey=null;
const allDialogs=["product-dialog","auth-dialog","account-dialog","cart-dialog","orders-dialog"];
function elt(tag,text,cls){
  const node=document.createElement(tag);
  if(text!==undefined)node.textContent=String(text);
  if(cls)node.className=cls;
  return node;
}
function status(message,kind=""){
  const node=get("status");node.textContent=message;node.className="status"+(kind?" "+kind:"");
}
function dialogStatus(id,message,error=false){
  const node=get(id);node.textContent=message;node.className="dialog-status"+(error?" error":"");
}
function openDialog(id){
  allDialogs.forEach(other=>{if(other!==id&&get(other).open)get(other).close();});
  if(!get(id).open)get(id).showModal();
}
function closeDialog(id){if(get(id).open)get(id).close();}
document.querySelectorAll("[data-close]").forEach(button=>button.addEventListener("click",()=>closeDialog(button.dataset.close)));
for(const id of allDialogs){get(id).addEventListener("click",event=>{if(event.target===get(id)){const rect=get(id).getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)closeDialog(id);}});}
async function request(path,method="GET",body){
  const options={method,headers:{},credentials:"same-origin"};
  if(method!=="GET"){
    options.headers["X-Demo-Request"]="1";
    if(session.authenticated&&session.csrf)options.headers["X-CSRF-Token"]=session.csrf;
    if(body!==undefined){options.headers["Content-Type"]="application/json";options.body=JSON.stringify(body);}
  }
  const response=await fetch(path,options);
  const payload=await response.json().catch(()=>({}));
  if(!response.ok){
    const detail=payload.detail;
    const error=new Error(detail?.message||"Request could not be completed ("+response.status+").");
    error.code=detail?.code;error.status=response.status;throw error;
  }
  return payload;
}
function header(){
  get("account").textContent=session.authenticated?session.username:"Account";
  get("saved-count").textContent=wishlist.length;
  get("bag-count").textContent=cart.count;
}
async function refreshAccount(){
  try{
    session=await request("/api/session");
    if(session.authenticated){
      const [bag,saved]=await Promise.all([request("/api/cart"),request("/api/wishlist")]);cart=bag;wishlist=saved;
    }else{cart={items:[],total_cents:0,count:0};wishlist=[];}
  }catch(error){
    if(error.status===401){session={authenticated:false};cart={items:[],total_cents:0,count:0};wishlist=[];}
    else throw error;
  }
  header();
}
function wishSaved(slug){return wishlist.some(product=>product.slug===slug);}
function categoryButtons(){
  document.querySelectorAll("[data-category]").forEach(button=>{
    const active=!savedOnly&&button.dataset.category===category;
    button.classList.toggle("active",active);button.setAttribute("aria-pressed",String(active));
  });
}
function renderProducts(){
  const container=get("products");container.replaceChildren();categoryButtons();header();
  const displayed=savedOnly?products.filter(product=>wishSaved(product.slug)):products;
  get("result-count").textContent=displayed.length+" fictional product"+(displayed.length===1?"":"s");
  get("collection-title").textContent=savedOnly?"Your saved objects.":category?category+" objects.":"Objects worth keeping.";
  get("collection-description").textContent=savedOnly?"Your account's saved fictional products.":"Browse original, thoughtfully illustrated fictional products.";
  for(const product of displayed){
    const card=elt("article",undefined,"product-card");
    const imageBox=elt("div",undefined,"product-image");
    const open=elt("button",undefined,"product-open");open.type="button";open.setAttribute("aria-label","View "+product.name);
    const img=elt("img");img.src=product.image;img.alt="Original fictional illustration of "+product.name;img.loading="lazy";
    open.append(img);open.addEventListener("click",()=>showProduct(product.slug));
    const heart=elt("button",wishSaved(product.slug)?"♥":"♡","heart"+(wishSaved(product.slug)?" saved":""));
    heart.setAttribute("aria-label",(wishSaved(product.slug)?"Remove from":"Save to")+" wishlist: "+product.name);
    heart.setAttribute("aria-pressed",String(wishSaved(product.slug)));
    heart.addEventListener("click",()=>toggleWish(product,!wishSaved(product.slug)));
    imageBox.append(open,heart,elt("span",product.category.toUpperCase(),"product-tag"));
    const meta=elt("div",undefined,"product-meta"),name=elt("button",product.name,"product-name");
    name.addEventListener("click",()=>showProduct(product.slug));
    meta.append(name,elt("span",money(product.price_cents),"product-price"));
    const bottom=elt("div",undefined,"card-bottom"),add=elt("button",product.stock?"Add to bag":"Out of stock","card-add");
    add.disabled=!product.stock;add.addEventListener("click",()=>addProduct(product,1));
    bottom.append(elt("small",product.stock?"In stock · "+product.stock+" demo units":"Out of stock"),add);
    card.append(imageBox,meta,bottom);container.append(card);
  }
  if(!displayed.length)container.append(elt("div",savedOnly?"No saved objects match these filters.":"No objects match the selected filters. Try resetting them.","empty-grid"));
}
async function loadCatalog(){
  const version=++requestVersion,params=new URLSearchParams({category,q:get("search").value,sort:get("sort").value,max_price:get("price").value,in_stock:String(get("stock").checked)});
  get("result-count").textContent="Loading collection…";
  try{
    const data=await request("/api/catalog?"+params);
    if(version!==requestVersion)return;
    products=data;renderProducts();
  }catch(error){if(version===requestVersion){products=[];renderProducts();status(error.message,"error");}}
}
function requireUser(action){
  if(session.authenticated){action();return;}
  pendingAction=action;authMode="login";renderAuth();openDialog("auth-dialog");
}
function renderAuth(){
  get("auth-title").textContent=authMode==="login"?"Welcome back.":"Create a demo account.";
  get("auth-submit").textContent=authMode==="login"?"Sign in":"Register fictional account";
  get("auth-switch").textContent=authMode==="login"?"New here? Create demo account":"Already registered? Sign in";
  get("auth-message").textContent="";
}
get("auth-switch").addEventListener("click",()=>{authMode=authMode==="login"?"register":"login";renderAuth();});
get("auth-form").addEventListener("submit",async event=>{
  event.preventDefault();if(busy)return;busy=true;get("auth-submit").disabled=true;dialogStatus("auth-message","Checking demo account…");
  try{
    session=await request("/api/"+authMode,"POST",{username:get("username").value,password:get("password").value});
    get("password").value="";await refreshAccount();renderProducts();closeDialog("auth-dialog");status("Signed in as "+session.username+".","success");
    const next=pendingAction;pendingAction=null;busy=false;if(next)await next();
  }catch(error){dialogStatus("auth-message",error.message,true);}
  finally{busy=false;get("auth-submit").disabled=false;}
});
get("auth-dialog").addEventListener("close",()=>{get("password").value="";});
get("account").addEventListener("click",()=>{
  if(!session.authenticated){pendingAction=null;authMode="login";renderAuth();openDialog("auth-dialog");}
  else{get("account-name").textContent="Signed in as "+session.username;openDialog("account-dialog");}
});
get("logout").addEventListener("click",async()=>{
  if(busy)return;busy=true;
  try{
    await request("/api/logout","POST");session={authenticated:false};cart={items:[],total_cents:0,count:0};wishlist=[];savedOnly=false;checkoutKey=null;pendingAction=null;closeDialog("account-dialog");header();await loadCatalog();status("Signed out of the demo account.","success");
  }catch(error){status(error.message,"error");}finally{busy=false;}
});
get("delete-account").addEventListener("click",async()=>{
  if(busy||!window.confirm("Delete your fictional account, cart, wishlist and all simulated order records? Shared demo stock will not be restored."))return;
  busy=true;
  try{
    await request("/api/account/delete","POST",{confirm:true});session={authenticated:false};cart={items:[],total_cents:0,count:0};wishlist=[];savedOnly=false;checkoutKey=null;pendingAction=null;closeDialog("account-dialog");header();await loadCatalog();status("Fictional account and its data deleted.","success");
  }catch(error){status(error.message,"error");}finally{busy=false;}
});
async function toggleWish(product,desired){
  requireUser(async()=>{
    if(busy)return;busy=true;
    try{
      await request("/api/wishlist/"+product.slug,"PUT",{saved:desired});
      wishlist=await request("/api/wishlist");renderProducts();status(desired?product.name+" saved to your wishlist.":product.name+" removed from your wishlist.","success");
      if(get("product-dialog").open){const button=get("detail-wish");if(button){button.textContent=desired?"♥ Saved":"♡ Save";button.setAttribute("aria-pressed",String(desired));}}
    }catch(error){status(error.message,"error");}
    finally{busy=false;}
  });
}
async function addProduct(product,quantity){
  requireUser(async()=>{
    if(busy)return;busy=true;
    try{
      const existing=cart.items.find(item=>item.slug===product.slug);
      const next=(existing?.quantity||0)+quantity;
      cart=await request("/api/cart/"+product.slug,"PUT",{quantity:next});
      checkoutKey=null;header();status(product.name+" added to your shopping bag.","success");
      if(get("product-dialog").open&&get("detail-message"))get("detail-message").textContent="Added to bag.";
    }catch(error){
      status(error.message,"error");
      if(get("product-dialog").open&&get("detail-message"))get("detail-message").textContent=error.message;
    }finally{busy=false;}
  });
}
async function showProduct(slug){
  try{
    const product=await request("/api/products/"+slug),target=get("detail-body");target.replaceChildren();
    const grid=elt("div",undefined,"detail-grid"),img=elt("img");img.src=product.image;img.alt="Original fictional illustration of "+product.name;
    const copy=elt("div",undefined,"detail-copy");
    copy.append(elt("div",product.category.toUpperCase()+" / OBJECT STUDY","eyebrow"));
    const title=elt("h2",product.name);title.id="detail-title";copy.append(title,elt("strong",money(product.price_cents),"detail-price"),elt("p",product.description));
    const qtyLine=elt("label",undefined,"quantity-line"),qty=elt("input");qty.type="number";qty.min="1";qty.max=String(Math.min(20,product.stock));qty.value="1";qty.setAttribute("aria-label","Quantity");qty.disabled=!product.stock;
    qtyLine.append(elt("span","Quantity"),qty,elt("span",product.stock?product.stock+" demo units available":"Currently out of stock"));copy.append(qtyLine);
    const actions=elt("div",undefined,"detail-actions"),add=elt("button",product.stock?"Add to bag ↗":"Out of stock","button primary"),save=elt("button",wishSaved(product.slug)?"♥ Saved":"♡ Save","button secondary");
    save.id="detail-wish";save.setAttribute("aria-pressed",String(wishSaved(product.slug)));add.disabled=!product.stock;
    add.addEventListener("click",()=>{const amount=Number(qty.value);if(!Number.isInteger(amount)||amount<1||amount>Math.min(product.stock,20)){get("detail-message").textContent="Choose a valid quantity.";return;}addProduct(product,amount);});
    save.addEventListener("click",()=>toggleWish(product,!wishSaved(product.slug)));
    actions.append(add,save);copy.append(actions);
    const message=elt("p",undefined,"dialog-status");message.id="detail-message";message.setAttribute("role","status");copy.append(message,elt("div","Original fictional product design for a software demonstration. Prices and inventory are synthetic. No real product, payment, delivery or warranty.","detail-box"));
    grid.append(img,copy);target.append(grid);openDialog("product-dialog");
  }catch(error){status(error.message,"error");}
}
function updateCheckoutButton(){
  get("checkout").disabled=busy||!cart.items.length||!get("checkout-confirm").checked||cart.items.some(item=>item.quantity>item.stock);
}
function renderCart(){
  header();const target=get("cart-items");target.replaceChildren();
  for(const item of cart.items){
    const row=elt("div",undefined,"cart-item"),img=elt("img");img.src=item.image;img.alt="Original fictional illustration of "+item.name;
    const info=elt("div",undefined,"cart-info");info.append(elt("strong",item.name),elt("small",money(item.price_cents)+" each · "+item.stock+" available"));
    if(item.quantity>item.stock)info.append(elt("small","Stock changed: reduce or remove this quantity."));
    const controls=elt("div",undefined,"cart-control"),less=elt("button","−","qty-button"),more=elt("button","+","qty-button"),remove=elt("button","Remove","cart-remove");
    less.setAttribute("aria-label","Decrease "+item.name);more.setAttribute("aria-label","Increase "+item.name);
    more.disabled=item.quantity>=Math.min(20,item.stock);
    less.addEventListener("click",()=>setCart(item.slug,item.quantity-1));more.addEventListener("click",()=>setCart(item.slug,item.quantity+1));remove.addEventListener("click",()=>setCart(item.slug,0));
    controls.append(less,elt("span",item.quantity),more,remove);
    if(item.quantity>item.stock&&item.stock>0){
      const adjust=elt("button","Use available","cart-remove");
      adjust.addEventListener("click",()=>setCart(item.slug,item.stock));controls.append(adjust);
    }
    info.append(controls);row.append(img,info,elt("strong",money(item.line_total_cents),"cart-line-total"));target.append(row);
  }
  if(!cart.items.length)target.append(elt("div","Your shopping bag is empty. Explore the fictional collection.","empty-dialog"));
  get("cart-total").textContent=money(cart.total_cents);updateCheckoutButton();
}
async function setCart(slug,quantity){
  if(busy)return;busy=true;updateCheckoutButton();
  try{cart=await request("/api/cart/"+slug,"PUT",{quantity});checkoutKey=null;get("checkout-confirm").checked=false;renderCart();dialogStatus("cart-message","Bag updated.");}
  catch(error){
    dialogStatus("cart-message",error.message,true);
    try{cart=await request("/api/cart");renderCart();}catch(_){}
  }finally{busy=false;updateCheckoutButton();}
}
get("cart-open").addEventListener("click",()=>requireUser(async()=>{
  try{cart=await request("/api/cart");get("checkout-confirm").checked=false;dialogStatus("cart-message","");renderCart();openDialog("cart-dialog");}
  catch(error){status(error.message,"error");}
}));
get("checkout-confirm").addEventListener("change",updateCheckoutButton);
get("checkout").addEventListener("click",async()=>{
  if(busy||!get("checkout-confirm").checked||!cart.items.length)return;
  busy=true;updateCheckoutButton();dialogStatus("cart-message","Creating fictional order…");
  // Reuse the key if a request fails before its response is received.
  if(!checkoutKey) checkoutKey=crypto.randomUUID().replace(/-/g,"");
  try{
    const order=await request("/api/checkout","POST",{confirm:true,checkout_key:checkoutKey});
    checkoutKey=null;get("checkout-confirm").checked=false;cart=await request("/api/cart");renderCart();await loadCatalog();
    dialogStatus("cart-message",order.reference+" created. This is a fictional order; no payment or shipment.");
    status("Simulated order "+order.reference+" created.","success");
  }catch(error){
    dialogStatus("cart-message",error.message,true);
    try{cart=await request("/api/cart");renderCart();}catch(_){}
  }finally{busy=false;updateCheckoutButton();}
});
async function showOrders(){
  try{
    const orders=await request("/api/orders"),target=get("order-list");target.replaceChildren();
    for(const order of orders){
      const panel=elt("section",undefined,"order"),head=elt("div",undefined,"order-head");
      head.append(elt("strong",order.reference+" · SIMULATED"),elt("strong",money(order.total_cents)));
      panel.append(head,elt("small",new Date(order.created_at).toLocaleString()));
      for(const item of order.items){
        const row=elt("div",undefined,"order-row");row.append(elt("span",item.name+" × "+item.quantity),elt("span",money(item.price_cents*item.quantity)));panel.append(row);
      }target.append(panel);
    }
    if(!orders.length)target.append(elt("div","No fictional orders yet.","empty-dialog"));openDialog("orders-dialog");
  }catch(error){status(error.message,"error");}
}
get("orders-open").addEventListener("click",showOrders);
get("saved").addEventListener("click",()=>requireUser(async()=>{
  savedOnly=!savedOnly;category="";get("search").value="";get("price").value="0";get("stock").checked=false;get("sort").value="featured";
  await loadCatalog();get("collection").scrollIntoView({behavior:"smooth"});
}));
document.querySelectorAll("[data-category]").forEach(button=>button.addEventListener("click",()=>{
  category=button.dataset.category;savedOnly=false;loadCatalog();if(button.classList.contains("nav-btn"))get("collection").scrollIntoView({behavior:"smooth"});
}));
get("reset-filters").addEventListener("click",()=>{category="";savedOnly=false;get("search").value="";get("price").value="0";get("stock").checked=false;get("sort").value="featured";loadCatalog();});
["price","sort","stock"].forEach(id=>get(id).addEventListener("change",loadCatalog));
let searchTimer;get("search").addEventListener("input",()=>{clearTimeout(searchTimer);searchTimer=setTimeout(loadCatalog,160);});
(async()=>{
  try{
    const health=await request("/api/health");
    if(health.mode==="public_sample")get("storage-note").textContent="Public fictional demo: separate account records, shared sample inventory, and ephemeral hosting. Data may reset without notice. Delete your account to remove your fictional order history.";
    await refreshAccount();await loadCatalog();
  }
  catch(error){status("Could not initialize the demo: "+error.message,"error");}
})();
