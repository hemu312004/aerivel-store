/* Actual frontend JS events against a temporary real HTTP API in a minimal DOM model.
   This is NOT a rendered browser test. No npm dependencies. */
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),os=require("node:os"),vm=require("node:vm"),net=require("node:net"),{spawn}=require("node:child_process"),{randomUUID}=require("node:crypto");
const root=path.resolve(__dirname,".."),html=fs.readFileSync(path.join(root,"static/index.html"),"utf8"),source=fs.readFileSync(path.join(root,"static/app.js"),"utf8");
const elements=new Map();
class Element{
  constructor(tag="div"){this.tag=tag;this._text="";this.children=[];this.listeners={};this.attributes={};this.dataset={};this.className="";this.disabled=false;this.value="";this.checked=false;this.open=false;this.classList={contains:name=>this.className.split(/\s+/).includes(name),toggle:(name,state)=>{const classes=new Set(this.className.split(/\s+/).filter(Boolean));if(state)classes.add(name);else classes.delete(name);this.className=[...classes].join(" ");}};}
  set id(value){this._id=value;elements.set(value,this);}get id(){return this._id;}
  set textContent(value){this._text=String(value);this.children=[];}get textContent(){return this._text+this.children.map(child=>child.textContent??String(child)).join("");}
  append(...nodes){this.children.push(...nodes);}replaceChildren(...nodes){this._text="";this.children=[...nodes];}
  setAttribute(name,value){this.attributes[name]=String(value);}
  addEventListener(name,listener){(this.listeners[name]??=[]).push(listener);}
  async dispatch(name){for(const fn of this.listeners[name]||[])await fn({target:this,preventDefault(){}});}
  click(){if(!this.disabled)return this.dispatch("click");}
  showModal(){this.open=true;}close(){this.open=false;this.dispatch("close");}scrollIntoView(){}
}
for(const match of html.matchAll(/<([a-z][\w-]*)\b([^>]*?)\bid="([^"]+)"[^>]*>/gi)){const e=new Element(match[1]);e.id=match[3];}
function get(id){return elements.get(id)||null;}
get("price").value="0";get("sort").value="featured";
const categoryButtons=[...html.matchAll(/<button data-category="([^"]*)" class="([^"]*)"/g)].map(m=>{const e=new Element("button");e.dataset.category=m[1];e.className=m[2];return e;});
const closeButtons=[...html.matchAll(/<button [^>]*?data-close="([^"]+)"/g)].map(m=>{const e=new Element("button");e.dataset.close=m[1];return e;});
const document={getElementById:get,createElement:tag=>new Element(tag),querySelectorAll:selector=>selector==="[data-close]"?closeButtons:selector==="[data-category]"?categoryButtons:[]};
async function waitFor(predicate,message){
  const deadline=Date.now()+10000;
  while(Date.now()<deadline){if(predicate())return;await new Promise(resolve=>setTimeout(resolve,35));}
  throw new Error(message);
}
async function main(){
  const listener=net.createServer();await new Promise(resolve=>listener.listen(0,"127.0.0.1",resolve));
  const port=listener.address().port;await new Promise(resolve=>listener.close(resolve));
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),"aerivel-ui-"));
  const server=spawn(process.env.PYTHON||"python3",[path.join(root,"run.py"),"--port",String(port)],{cwd:root,env:{...process.env,AERIVEL_DB:path.join(temp,"ui.sqlite3"),SECURE_COOKIES:"0",PUBLIC_DEMO:"0"},stdio:"ignore"});
  let cookie="",base="http://127.0.0.1:"+port;
  const requests=[];
  async function fetchLocal(url,options={}){
    assert.ok(url.startsWith("/api/"),"No third-party requests allowed");
    requests.push({url,method:options.method||"GET"});
    const headers={...(options.headers||{})};if(cookie)headers.Cookie=cookie;
    const response=await fetch(base+url,{...options,headers});
    const set=response.headers.get("set-cookie");
    if(set){const first=set.split(";")[0];cookie=first.endsWith("=")||first.endsWith('=""')?"":first;}
    return response;
  }
  try{
    await waitFor(()=>server.exitCode!==null||true,"startup");
    for(let i=0;i<100;i++){try{if((await fetch(base+"/api/health")).ok)break;}catch(_){}await new Promise(r=>setTimeout(r,60));if(i===99)throw new Error("server startup failed");}
    const context={document,fetch:fetchLocal,URLSearchParams,Intl,Date,crypto:{randomUUID},setTimeout,clearTimeout,console};
    vm.createContext(context);vm.runInContext(source,context,{filename:"static/app.js"});
    await waitFor(()=>get("products").children.length===20,"catalogue not rendered");
    assert.equal(get("result-count").textContent,"20 fictional products");
    const living=categoryButtons.find(b=>b.dataset.category==="Living");
    await living.click();await waitFor(()=>get("result-count").textContent==="5 fictional products","category filter incorrect");
    await get("reset-filters").click();await waitFor(()=>get("products").children.length===20,"reset failed");
    console.log("PASS: actual UI loads 20 real catalog records, filters category and resets.");

    const first=get("products").children[0];
    await first.children[0].children[0].click();
    await waitFor(()=>get("product-dialog").open===true,"detail did not open");
    assert.equal(get("detail-title").textContent,"Arc No. 01 Lamp");
    const copy=get("detail-body").children[0].children[1];
    await copy.children.find(node=>node.className==="detail-actions").children[0].click();
    assert.equal(get("auth-dialog").open,true);
    await get("auth-switch").click();assert.equal(get("auth-submit").textContent,"Register fictional account");
    get("username").value="ui-demo-shopper";get("password").value="disposable-demo-password";
    await get("auth-form").dispatch("submit");
    await waitFor(()=>get("bag-count").textContent==="1","pending add did not reach real API");
    assert.equal(get("account").textContent,"ui-demo-shopper");
    console.log("PASS: detail, guest auth prompt, registration and persistent add-to-bag event.");

    await get("products").children[0].children[0].children[1].click();
    await waitFor(()=>get("saved-count").textContent==="1","wishlist failed");
    await get("saved").click();await waitFor(()=>get("result-count").textContent==="1 fictional product","saved view failed");
    await get("reset-filters").click();await waitFor(()=>get("products").children.length===20,"reset saved failed");
    console.log("PASS: real wishlist and saved-product view.");

    await get("cart-open").click();await waitFor(()=>get("cart-dialog").open&&get("cart-items").children.length===1,"cart drawer failed");
    assert.equal(get("cart-total").textContent,"$129.00");
    const controls=get("cart-items").children[0].children[1].children.find(node=>node.className==="cart-control");
    await controls.children[2].click();await waitFor(()=>get("cart-total").textContent==="$258.00","quantity update failed");
    assert.equal(get("checkout").disabled,true);get("checkout-confirm").checked=true;await get("checkout-confirm").dispatch("change");assert.equal(get("checkout").disabled,false);
    await get("checkout").click();await waitFor(()=>get("bag-count").textContent==="0"&&get("cart-message").textContent.includes("fictional order"),"checkout event did not create demo order");
    get("cart-dialog").close();await get("account").click();await get("orders-open").click();
    await waitFor(()=>get("orders-dialog").open&&get("order-list").children.length===1,"order history failed");
    assert.ok(get("order-list").textContent.includes("SIMULATED"));assert.ok(get("order-list").textContent.includes("Arc No. 01 Lamp × 2"));
    console.log("PASS: cart quantity, explicit confirmation, actual simulated checkout, order history.");
    get("orders-dialog").close();await get("account").click();await get("logout").click();await waitFor(()=>get("account").textContent==="Account","logout failed");
    await get("account").click();get("username").value="ui-demo-shopper";get("password").value="disposable-demo-password";
    await get("auth-form").dispatch("submit");await waitFor(()=>get("account").textContent==="ui-demo-shopper","re-login failed");
    await get("account").click();await get("orders-open").click();await waitFor(()=>get("order-list").textContent.includes("Arc No. 01 Lamp × 2"),"persisted order missing");
    console.log("PASS: logout and re-login restore account order history; local-only API traffic.");
  }finally{
    server.kill();await new Promise(resolve=>{if(server.exitCode!==null)resolve();else server.once("exit",resolve);});
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
