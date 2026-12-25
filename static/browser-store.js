"use strict";
// Browser-only model. Routes are internal function names, not network requests.
function createBrowserStore(catalog, storage) {
  const key="aerivel-browser-edition:v1";
  const bySlug=new Map(catalog.map(p=>[p.slug,p]));
  const fresh=()=>({cart:{},wishlist:[],orders:[],sequence:0,stock:Object.fromEntries(catalog.map(p=>[p.slug,p.stock]))});
  const error=message=>{throw new Error(message);};
  function load(){
    const raw=storage.getItem(key);if(!raw)return fresh();
    try {
      const s=JSON.parse(raw);
      if(!s||!s.cart||!Array.isArray(s.wishlist)||!Array.isArray(s.orders)||!Number.isInteger(s.sequence)||!s.stock)throw Error();
      if(Object.entries(s.cart).some(([slug,qty])=>!bySlug.has(slug)||!Number.isInteger(qty)||qty<1||qty>20))throw Error();
      if(s.wishlist.some(slug=>!bySlug.has(slug)))throw Error();
      if(catalog.some(p=>!Number.isInteger(s.stock[p.slug])||s.stock[p.slug]<0||s.stock[p.slug]>p.stock))throw Error();
      if(s.orders.some(o=>!o||typeof o.reference!=="string"||typeof o.created_at!=="string"||!Array.isArray(o.items)||!Number.isInteger(o.total_cents)||o.items.some(i=>!bySlug.has(i.slug)||!Number.isInteger(i.quantity)||i.quantity<1||i.quantity>20||i.price_cents!==bySlug.get(i.slug).price_cents||i.name!==bySlug.get(i.slug).name)))throw Error();
      return s;
    } catch(_){error("Local demo data is invalid. Open My studio and reset local data.");}
  }
  function save(s){try{storage.setItem(key,JSON.stringify(s));}catch(_){error("Browser storage is unavailable or full. Enable local storage or reset the demo.");}}
  const product=(slug,s)=>{const p=bySlug.get(slug);if(!p)error("Unknown product.");return {...p,stock:s.stock[slug]};};
  const bag=s=>{
    const items=Object.entries(s.cart).map(([slug,quantity])=>({...product(slug,s),quantity,line_total_cents:product(slug,s).price_cents*quantity}));
    return {items,total_cents:items.reduce((sum,i)=>sum+i.line_total_cents,0),count:items.reduce((sum,i)=>sum+i.quantity,0)};
  };
  function request(path,method="GET",body={}){
    const s=load(), [route,query=""]=path.split("?");
    const p=new URLSearchParams(query);
    if(route==="/api/catalog"&&method==="GET"){
      const q=(p.get("q")||"").toLowerCase().trim(),category=p.get("category")||"",price=Number(p.get("max_price")||0);
      let result=catalog.map(x=>product(x.slug,s)).filter(x=>(!category||x.category===category)&&(!q||[x.name,x.description,x.category].some(v=>v.toLowerCase().includes(q)))&&(!price||x.price_cents<=price)&&(p.get("in_stock")!=="true"||x.stock>0));
      switch(p.get("sort")){case "price_asc":result.sort((a,b)=>a.price_cents-b.price_cents);break;case "price_desc":result.sort((a,b)=>b.price_cents-a.price_cents);break;case "name_asc":result.sort((a,b)=>a.name.localeCompare(b.name));break;}
      return result;
    }
    if(route.startsWith("/api/products/")&&method==="GET")return product(route.slice(14),s);
    if(route==="/api/cart"&&method==="GET")return bag(s);
    if(route.startsWith("/api/cart/")&&method==="PUT"){
      const slug=route.slice(10),p=product(slug,s),qty=body.quantity;
      if(!Number.isInteger(qty)||qty<0||qty>20||qty>p.stock)error("Choose a quantity within available sample stock.");
      if(qty===0)delete s.cart[slug];else s.cart[slug]=qty;
      save(s);return bag(s);
    }
    if(route==="/api/wishlist"&&method==="GET")return s.wishlist.map(slug=>product(slug,s));
    if(route.startsWith("/api/wishlist/")&&method==="PUT"){
      const slug=route.slice(14);product(slug,s);
      s.wishlist=s.wishlist.filter(x=>x!==slug);if(body.saved===true)s.wishlist.push(slug);save(s);return {saved:body.saved===true};
    }
    if(route==="/api/orders"&&method==="GET")return s.orders.slice().reverse();
    if(route==="/api/checkout"&&method==="POST"){
      if(body.confirm!==true)error("Confirm the fictional order first.");
      if(s.orders.length>=100)error("Demo order limit reached. Reset local data to start again.");
      const b=bag(s);if(!b.items.length)error("Your bag is empty.");
      if(b.items.some(i=>i.quantity>i.stock))error("Sample stock changed. Update your bag.");
      for(const i of b.items)s.stock[i.slug]-=i.quantity;
      const order={reference:"LOCAL-"+String(++s.sequence).padStart(6,"0"),created_at:new Date().toISOString(),total_cents:b.total_cents,items:b.items.map(({slug,name,price_cents,quantity})=>({slug,name,price_cents,quantity}))};
      s.orders.push(order);s.cart={};save(s);return order;
    }
    error("Unsupported browser demo action.");
  }
  return {request,reset:()=>storage.removeItem(key)};
}
if(typeof module!=="undefined")module.exports={createBrowserStore};
