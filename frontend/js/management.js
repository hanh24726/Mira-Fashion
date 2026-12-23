import {accountRequest as api, categories, product} from "./services/api.js";
import {sortSizes} from "./size-order.js";
import {el,flatten,picture,price} from "./catalog-ui.js";
import {action,button,errorAt,orderInfo,output,pager,states,adminNotice} from "./forms.js?v=admin-notices";
const host=document.querySelector("#workspace");
const message=document.querySelector("#message");
function stockNotice() {
  adminNotice("Đã cập nhật tồn kho sản phẩm");
}
const valueOf=form=>Object.fromEntries(new FormData(form));
const setHead=(title,subtitle)=>{
  document.querySelector("#admin-title").textContent=title;
  document.querySelector("#admin-subtitle").textContent=subtitle;
};
const statusBadge=(label,kind="")=>el("span",label,"admin-status"+(kind?" "+kind:""));
const table=headers=>{
  const wrap=el("div",undefined,"admin-table-wrap");
  const grid=el("table",undefined,"admin-table");
  const head=el("thead"),line=el("tr");
  for(const title of headers) line.append(el("th",title));
  head.append(line);grid.append(head);
  const body=el("tbody");grid.append(body);wrap.append(grid);
  return {wrap,body};
};

function field(form,key,title,options={}) {
  const label=el("label",title);
  const input=el(options.choices ? "select" : "input");
  input.name=key;
  if (options.choices) {
    for (const [value,name] of options.choices) input.add(new Option(name,value));
  } else {
    input.type=options.type || "text";
    if (options.min!==undefined) input.min=options.min;
    if (options.max!==undefined) input.max=options.max;
  }
  input.required=options.required ?? true;
  if (options.value!==undefined) input.value=options.value;
  label.append(input); form.append(label);
  return input;
}
function form(title,area=host) {
  const f=el("form",undefined,"filters");
  f.append(el("h3",title)); area.append(f);
  return f;
}
function submit(f,title,fn) {
  f.append(el("button",title,"button primary"));
  f.onsubmit=action(async()=>fn(valueOf(f)),message);
}
const yesNo=[["1","Đang bật"],["0","Đang tắt"]];
const options=nodes=>flatten(nodes).map(({node,path})=>[node.id,path.map(n=>n.name).join(" / ")]);
const listChoices=values=>values.map(v=>[v,v]);
const csv=value=>value.split("\n").map(v=>v.trim()).filter(Boolean);
function multiline(f,key,title,values) {
  const label=el("label",title);
  const input=el("textarea");
  input.required=true; input.name=key; input.value=values.join("\n");
  label.append(input); f.append(label);
}
async function productView() {
  const nodes=await categories();
  const categoryNames=new Map(flatten(nodes).map(({node})=>[node.id,node.name]));
  const lookup=el("form",undefined,"admin-toolbar");
  const term=field(lookup,"search","Tìm sản phẩm",{required:false});
  term.placeholder="Tên hoặc mã sản phẩm";
  const category=field(lookup,"category_id","Danh mục",{choices:[["","Tất cả danh mục"],...options(nodes)],required:false});
  const sort=field(lookup,"sort","Sắp xếp",{choices:[
    ["newest","Mới thêm trước"],["stock_desc","Tồn kho: cao đến thấp"],
    ["stock_asc","Tồn kho: thấp đến cao"],["category","Theo danh mục"],
    ["name_asc","Tên: A–Z"],["name_desc","Tên: Z–A"]],required:false});
  const list=el("section"), editor=el("section",undefined,"admin-editor");
  host.append(lookup,list,editor);editor.hidden=true;
  function showList() {
    lookup.hidden=false;list.hidden=false;editor.hidden=true;
    setHead("Quản lý sản phẩm","Danh sách sản phẩm và tồn kho đang bán");
  }
  async function edit(id) {
    let p={name:"",price:"",brand:"",image_url:"",colors:[],sizes:[]}, inventory={active:true,variants:[]};
    if (id) [p,inventory]=await Promise.all([product(id),api("products/"+id+"/availability")]);
    lookup.hidden=true;list.hidden=true;editor.hidden=false;
    setHead(id?"Sửa sản phẩm #"+id:"Thêm sản phẩm","Cập nhật thông tin, hình ảnh và tồn kho");
    editor.replaceChildren(button("← Danh sách sản phẩm",showList,message));
    if(id) {
      const preview=el("div",undefined,"admin-product-preview");
      preview.append(picture(p),el("strong",p.name));
      editor.append(preview);
    }
    const f=form(id ? "Sửa sản phẩm #"+id : "Thêm sản phẩm",editor);
    f.classList.add("admin-edit-form");
    field(f,"name","Tên",{value:p.name});
    field(f,"category_id","Danh mục",{choices:options(nodes),value:p.category_id});
    field(f,"price","Giá (₫)",{type:"number",min:1,value:p.price});
    field(f,"brand","Thương hiệu",{value:p.brand || "",required:false});
    field(f,"image_url","URL ảnh",{type:"url",value:p.image_url || "",required:false});
    multiline(f,"colors","Màu (mỗi dòng một lựa chọn)",p.colors || []);
    multiline(f,"sizes","Size (mỗi dòng một lựa chọn)",sortSizes(p.sizes || []));
    field(f,"active","Trạng thái bán",{choices:[["1","Đang bán"],["0","Ngừng bán"]],value:inventory.active?"1":"0"});
    submit(f,"Lưu sản phẩm",async data=>{
      const saved=await api("admin/products"+(id?"/"+id:""),id?"PATCH":"POST",
        {...data,category_id:Number(data.category_id),price:Number(data.price),active:data.active==="1",
         image_url:data.image_url || null,colors:csv(data.colors),sizes:sortSizes(csv(data.sizes))});
      await load(1); await edit(saved.id); output(message,"Đã lưu sản phẩm.");
    });
    if (id) {
      const stock=form("Tồn kho sản phẩm",editor);
      stock.classList.add("admin-stock-form");
      const count=field(stock,"stock","Số lượng tồn kho",{type:"number",min:0,max:2147483647});
      count.value=inventory.variants.reduce((sum,v)=>sum+Number(v.stock),0);
      const saveStock=el("button","Cập nhật tồn kho","button primary");
      saveStock.type="submit";
      const feedback=el("p",undefined,"stock-feedback");
      feedback.setAttribute("role","alert");
      stock.append(saveStock,feedback);
      stock.onsubmit=async event=>{
        event.preventDefault();
        saveStock.disabled=true;feedback.textContent="Đang cập nhật…";
        try {
          await api("admin/products/"+id+"/total-stock","POST",{stock:Number(count.value)});
        } catch(error) {
          feedback.textContent=error.status===404 || error.status===405 || error.message==="Not Found"
            ? "Máy chủ chưa nạp chức năng cập nhật tồn kho mới. Vui lòng khởi động lại server."
            : error.message;
          adminNotice(feedback.textContent,true);
          feedback.textContent="";
          saveStock.disabled=false;return;
        }
        stockNotice();
        try { await load(1); showList(); message.replaceChildren(); }
        catch(error) { feedback.textContent="Đã lưu tồn kho. Không tải lại được danh sách: "+error.message; }
        finally { saveStock.disabled=false; }
      };
    }
    editor.scrollIntoView({block:"start"});
  }
  async function load(page) {
    const query=new URLSearchParams({page,limit:12,search:term.value.trim(),sort:sort.value});
    if (category.value) query.set("category_id",category.value);
    const result=await api("admin/products?"+query);
    const heading=el("div",undefined,"admin-list-header");
    heading.append(el("h2",result.total.toLocaleString("vi-VN")+" sản phẩm"));
    list.replaceChildren(heading);
    const {wrap,body}=table(["Sản phẩm","Danh mục","Giá","Tồn kho","Trạng thái","Thao tác"]);
    for (const p of result.products) {
      const row=el("tr"),cell=el("td"),item=el("div",undefined,"admin-product-cell"),name=el("div");
      name.append(el("strong",p.name),el("small","#"+p.id+(p.brand?" · "+p.brand:"")));
      item.append(picture(p),name);cell.append(item);
      const action=el("td",undefined,"admin-product-actions");
      action.append(button("Sửa",()=>edit(p.id),message),button("Xóa",async()=>{
        if (!confirm("Bạn chắc chắn muốn xóa sản phẩm “"+p.name+"”?")) return;
        await api("admin/products/"+p.id,"DELETE");
        await load(page>1 && result.products.length===1?page-1:page);
        output(message,"Đã xóa sản phẩm.");
      },message));
      const cost=el("td",price(p.price),"admin-price");
      const state=el("td");state.append(statusBadge(p.active?"Đang bán":"Ngừng bán",p.active?"":"off"));
      row.append(cell,el("td",categoryNames.get(p.category_id)||"—"),cost,
        el("td",Number(p.stock).toLocaleString("vi-VN")),state,action);
      body.append(row);
    }
    list.append(wrap);
    pager(list,page,page<result.total_pages,load,message);
  }
  submit(lookup,"Tìm",()=>load(1));
  category.onchange=sort.onchange=()=>load(1).catch(error=>errorAt(message,error));
  lookup.append(button("＋ Thêm sản phẩm",()=>edit(),message));
  showList();
  await load(1);
}
async function categoryView() {
  const nodes=await categories();
  const opts=options(nodes);
  const toolbar=el("div",undefined,"admin-toolbar");
  toolbar.classList.add("category-toolbar");
  toolbar.append(button("＋ Thêm danh mục lớn",()=>edit(),message));
  const list=el("div",undefined,"admin-category-list");
  const editor=el("section",undefined,"admin-editor");editor.hidden=true;
  host.append(toolbar,list,editor);
  function edit(node=null,parentId=null) {
    editor.hidden=false;editor.replaceChildren();
    editor.append(el("h2",node?"Sửa danh mục: "+node.name:"Thêm danh mục"));
    const f=form("Thông tin danh mục",editor);
    field(f,"name","Tên danh mục",{value:node?.name || ""});
    field(f,"parent_id","Danh mục cha",{choices:[["","Không có (danh mục lớn)"],...opts],required:false,value:node?.parent_id ?? parentId ?? ""});
    submit(f,"Lưu danh mục",async d=>{
      await api("admin/categories"+(node?"/"+node.id:""),node?"PATCH":"POST",{name:d.name,parent_id:d.parent_id?Number(d.parent_id):null});
      host.replaceChildren();await categoryView();output(message,"Đã lưu danh mục.");
    });
    editor.scrollIntoView({block:"nearest"});
  }
  function remove(node) {
    return button("Xóa",async()=>{
      if (!confirm("Bạn chắc chắn muốn xóa danh mục “"+node.name+"”?")) return;
      await api("admin/categories/"+node.id,"DELETE");
      host.replaceChildren();await categoryView();output(message,"Đã xóa danh mục.");
    },message);
  }
  function item(node,depth=0) {
    if (node.children.length) {
      const group=el("details");
      const summary=el("summary");
      summary.append(el("span",node.name));
      const controls=el("div",undefined,"category-actions");
      if (node.parent_id===null) controls.append(button("＋ Thêm",()=>edit(null,node.id),message));
      controls.append(button("Sửa",()=>edit(node),message),remove(node));
      controls.onclick=event=>{event.preventDefault();event.stopPropagation();};
      summary.append(controls);
      group.append(summary);
      for(const child of node.children) group.append(item(child,depth+1));
      return group;
    }
    const row=el("div",undefined,"admin-category-child");
    row.style.paddingLeft=(1.5+depth*.65)+"rem";
    row.append(el("span",node.name));
    const controls=el("div",undefined,"category-actions");
    if (node.parent_id===null) controls.append(button("＋ Thêm",()=>edit(null,node.id),message));
    controls.append(button("Sửa",()=>edit(node),message),remove(node));
    row.append(controls);
    return row;
  }
  for(const node of nodes) list.append(item(node));
}
function localDate(value) {
  if (!value) return "";
  const date=new Date(value+"Z");
  return new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
}
async function promotionView() {
  const list=el("section",undefined,"admin-promo-list"),editor=el("section",undefined,"admin-editor");
  editor.hidden=true;host.append(list,editor);
  function edit(p={}) {
    editor.hidden=false;editor.replaceChildren();
    const f=form(p.id?"Sửa khuyến mại":"Thêm khuyến mại",editor);
    f.classList.add("promo-edit-form");
    field(f,"code","Mã",{value:p.code || ""});
    field(f,"kind","Loại",{choices:[["percent","Phần trăm"],["fixed","Số tiền (₫)"]],value:p.kind || "percent"});
    for (const [key,title,min] of [["amount","Giá trị giảm",1],["minimum","Đơn tối thiểu (₫)",0],["usage_limit","Giới hạn lượt",1]])
      field(f,key,title,{type:"number",min,value:p[key] ?? ""});
    for (const [key,title] of [["starts_at","Bắt đầu"],["ends_at","Kết thúc"]])
      field(f,key,title+" (giờ địa phương)",{type:"datetime-local",value:localDate(p[key])});
      field(f,"active","Kích hoạt",{choices:yesNo,value:p.active===false || p.active===0?"0":"1"});
    submit(f,"Lưu mã",async d=>{
      for (const key of ["amount","minimum","usage_limit"]) d[key]=Number(d[key]);
      for (const key of ["starts_at","ends_at"]) d[key]=new Date(d[key]).toISOString();
      d.active=d.active==="1";
        const saved=await api("admin/promotions"+(p.id?"/"+p.id:""),p.id?"PATCH":"POST",d);
        const persisted=await api("admin/promotions/"+saved.id);
        if (persisted.active!==d.active) throw new Error("Trạng thái kích hoạt chưa được lưu. Vui lòng thử lại.");
      const url=new URL(location.href);url.searchParams.delete("promotion");window.history.replaceState(null,"",url);
      await load(1); list.hidden=false;editor.hidden=true; output(message,"Đã lưu khuyến mại.");
    });
    const actions=el("div",undefined,"promo-edit-actions");
    const save=f.lastElementChild;
    const cancel=button("Hủy chỉnh sửa",async()=>{
      const id=new URLSearchParams(location.search).get("promotion");
      if (id) await showDetail(Number(id));
      else {editor.hidden=true;list.hidden=false;}
    },message);
    actions.append(cancel,save);f.append(actions);
    editor.scrollIntoView({block:"nearest"});
  }
  async function load(page) {
    const rows=await api("admin/promotions?page="+page);
    const top=el("div",undefined,"admin-list-header");
    top.append(el("h2","Danh sách mã khuyến mại"),button("＋ Tạo mã mới",()=>{list.hidden=true;edit();},message));
    list.replaceChildren(top);
    const metrics=el("div",undefined,"admin-metrics");
    const current=rows.filter(r=>r.active && new Date(r.starts_at+"Z")<=new Date() && new Date(r.ends_at+"Z")>new Date());
    for(const [label,count] of [["Mã đang phát hành",current.length],["Lượt đã lưu",rows.reduce((n,r)=>n+Number(r.claimed_count||0),0)],
      ["Lượt đã sử dụng",rows.reduce((n,r)=>n+Number(r.used_count||0),0)]]) {
      const tile=el("div",undefined,"admin-metric");tile.append(el("span",label),el("strong",String(count)));metrics.append(tile);
    }
    list.append(metrics,el("p","Thống kê của "+rows.length+" mã trên trang này.","admin-promo-caption"));
    const {wrap,body}=table(["Mã","Mức giảm","Đơn tối thiểu","Còn lượt","Trạng thái","Thao tác"]);
    for (const r of rows) {
      const remaining=Math.max(0,Number(r.usage_limit)-Number(r.used_count||0));
      const offer=r.kind==="percent"?"GIẢM "+r.amount+"%":"GIẢM "+price(r.amount);
      const now=Date.now(),start=new Date(r.starts_at+"Z").getTime(),end=new Date(r.ends_at+"Z").getTime();
      const status=!r.active?"Đã tắt":now<start?"Sắp diễn ra":now>=end?"Đã kết thúc":remaining?"Đang phát hành":"Hết lượt";
      const row=el("tr"),state=el("td"),actions=el("td",undefined,"admin-product-actions");
      state.append(statusBadge(status,status==="Đang phát hành"?"":"off"));
      const url=new URL(location.href);url.searchParams.set("promotion",r.id);
      const detail=el("a","Xem chi tiết","button");detail.href=url;
        actions.append(detail,button(r.active?"Tắt":"Bật",()=>togglePromo(r,page),message),
          button("Xóa",()=>removePromo(r.id,page),message));
      row.append(el("td",r.code),el("td",offer),el("td",price(r.minimum)),el("td",String(remaining)),state,actions);
      body.append(row);
    }
    if(rows.length) list.append(wrap);
    else list.append(el("p","Chưa có mã khuyến mại."));
    pager(list,page,rows.length===30,load,message);
  }
  async function removePromo(id,page=1) {
    if (!confirm("Bạn có chắc chắn muốn xóa mã khuyến mại này?")) return;
    await api("admin/promotions/"+id,"DELETE");
    if (new URLSearchParams(location.search).has("promotion")) {
      const url=new URL(location.href);url.searchParams.delete("promotion");window.history.replaceState(null,"",url);
    }
    editor.hidden=true;list.hidden=false;await load(page);output(message,"Đã xóa mã khuyến mại.");
  }
    async function togglePromo(p,page=null) {
    const label=p.active?"tạm dừng":"kích hoạt lại";
    if (!confirm("Bạn có chắc chắn muốn "+label+" mã "+p.code+"?")) return;
      const result=await api("admin/promotions/"+p.id+"/activation","PATCH",{active:!p.active});
      if (result.active!==!p.active) throw new Error("Trạng thái kích hoạt chưa được lưu.");
      if (page!==null) await load(page);
      else await showDetail(p.id);
    output(message,p.active?"Đã tạm dừng mã.":"Đã kích hoạt lại mã.");
  }
  async function showDetail(id) {
    const r=await api("admin/promotions/"+id);
    list.hidden=true;editor.hidden=false;
    const info=el("article",undefined,"admin-order-detail promo-detail");
    editor.replaceChildren(info);
    const heading=el("div",undefined,"promo-detail-heading");
    const title=el("div");title.append(el("h2","Chi tiết mã "+r.code),el("p","Thông tin và tình trạng mã giảm giá"));
    heading.append(title,statusBadge(r.active?"Đang bật":"Đã tạm dừng",r.active?"":"off"));info.append(heading);
    function facts(title,values) {
      const section=el("section",undefined,"promo-facts-section");
      const grid=el("dl",undefined,"promo-facts");
      section.append(el("h3",title),grid);
      for (const [label,value] of values) {
        const item=el("div");item.append(el("dt",label),el("dd",String(value)));grid.append(item);
      }
      return section;
    }
    info.append(facts("Thông tin mã",[["Mã giảm giá",r.code],
      ["Mức giảm",r.kind==="percent"?r.amount+"%":price(r.amount)],["Đơn tối thiểu",price(r.minimum)]]),
      facts("Thời gian và sử dụng",[["Giới hạn lượt",r.usage_limit],["Lượt đã lưu",r.claimed_count],
      ["Lượt đã sử dụng",r.used_count],["Bắt đầu",new Date(r.starts_at+"Z").toLocaleString("vi-VN")],
      ["Kết thúc",new Date(r.ends_at+"Z").toLocaleString("vi-VN")]]));
    const actions=el("div",undefined,"promo-detail-actions");
    actions.append(button("Chỉnh sửa",()=>edit(r),message),
      button(r.active?"Tạm dừng mã":"Kích hoạt lại mã",()=>togglePromo(r),message),
      button("Xóa mã",()=>removePromo(id),message));
    info.append(actions);
  }
  const id=new URLSearchParams(location.search).get("promotion");
  if (id && /^\d+$/.test(id)) await showDetail(Number(id));
  else await load(1);
}
async function orderView() {
  const f=el("form",undefined,"admin-toolbar admin-order-toolbar");host.append(f);
  const status=field(f,"status","Trạng thái",{choices:[["","Tất cả"],...Object.entries(states)],required:false});
  const list=el("div",undefined,"admin-order-list"),editor=el("div",undefined,"admin-editor");
  editor.hidden=true;host.append(list,editor);
  async function edit(id) {
    const order=await api("admin/orders/"+id);
    f.hidden=true;list.hidden=true;
    const info=el("article",undefined,"admin-order-detail");editor.hidden=false;editor.replaceChildren(info);
    info.append(el("h2","Chi tiết đơn #"+order.id));
    const details=table(["Khách hàng","Điện thoại","Địa chỉ","Trạng thái","Thanh toán"]);
    const detailRow=el("tr");
      for (const value of [order.recipient,order.phone,order.address,states[order.status],order.method==="vnpay"
        ? (order.payment_status==="paid"?"VNPAY · Đã thanh toán":"VNPAY · Chưa thanh toán")
        : (order.payment_status==="paid"?"Đã thu COD":"Chưa thu COD")])
      detailRow.append(el("td",value));
    details.body.append(detailRow);info.append(details.wrap);
    if (order.customer_note) info.append(el("p","Ghi chú khách hàng: "+order.customer_note));
    info.classList.add("admin-order-detail");
    const products=table(["Sản phẩm","Phân loại","Số lượng","Đơn giá","Thành tiền"]);
    info.append(el("h3","Sản phẩm trong đơn"),products.wrap);
    for (const item of order.items) {
      const line=el("tr"),cell=el("td",undefined,"admin-order-product");
      const productLink=el("a");productLink.href="../pages/product-detail.html?id="+item.product_id;
      productLink.append(picture(item),el("strong",item.name));
      cell.append(productLink);
      line.append(cell,el("td",item.color+" / "+item.size),el("td",String(item.quantity)),
        el("td",price(item.unit_price)),el("td",price(item.unit_price*item.quantity)));
      products.body.append(line);
    }
    info.append(el("p","Tạm tính: "+price(order.subtotal)+" · Giảm: "+price(order.discount)+" · Tổng cộng: "+price(order.total)));
    const history=table(["Thời gian","Trạng thái","Ghi chú"]);
    for (const entry of order.history) {
      const row=el("tr");row.append(el("td",entry.created_at.replace("T"," ")),el("td",states[entry.status]),el("td",entry.reason || "—"));
      history.body.append(row);
    }
    info.append(el("h3","Lịch sử trạng thái"),history.wrap);
    editor.scrollIntoView({block:"nearest"});
    const next={pending:"approved",approved:"shipping",shipping:"completed"}[order.status];
    async function change(payload) {
      await api("admin/orders/"+id,"PATCH",payload);
      if (payload.status==="cancelled") {
        const url=new URL(location.href);url.searchParams.delete("order");window.history.replaceState(null,"",url);
        f.hidden=false;list.hidden=false;editor.hidden=true;
      } else await edit(id);
      output(message,"Đã cập nhật trạng thái.");
      try {await load(1);} catch(error) {adminNotice("Đã cập nhật đơn. Chưa tải lại được danh sách.",true);}
    }
    if (next) {
      const labels={approved:"Duyệt đơn",shipping:"Chuyển đang giao",completed:"Hoàn tất đơn"};
      info.append(button(labels[next],async()=>{
        let cashReceived=false;
          if (next==="completed" && order.method!=="vnpay") {
          cashReceived=confirm("Bạn đã thu đủ tiền COD cho đơn hàng này?");
          if (!cashReceived) return;
        }
        await change({status:next,cash_received:cashReceived});
      },message));
    }
    if (["pending","approved"].includes(order.status)) info.append(button("Hủy đơn",async()=>{
      if (confirm("Bạn có chắc chắn muốn hủy đơn hàng này?")) await change({status:"cancelled"});
    },message));
  }
  async function load(page) {
    const rows=await api("admin/orders?"+new URLSearchParams({page,status:status.value}));
    list.replaceChildren();
    if (!rows.length) list.append(el("p","Chưa có đơn phù hợp."));
    const {wrap,body}=table(["Mã đơn","Mã tài khoản","Khách hàng","Ngày đặt","Tổng tiền","Trạng thái","Thao tác"]);
    for (const r of rows) {
      const row=el("tr");
      const state=el("td");state.append(statusBadge(states[r.status],r.status==="pending"?"pending":r.status==="cancelled"?"off":""));
      const action=el("td"),a=el("a","Xem chi tiết","button"),url=new URL(location.href);
      url.searchParams.set("order",r.id);a.href=url;
      a.onclick=async event=>{
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        try {await edit(r.id);window.history.pushState(null,"",url);}
        catch(error) {errorAt(message,error);}
      };
      action.append(a);
      row.append(el("td","#"+r.id),el("td","#"+r.user_id),el("td",r.recipient),el("td",new Date(r.created_at).toLocaleDateString("vi-VN")),
        el("td",price(r.total),"admin-price"),state,action);
      body.append(row);
    }
    if (rows.length) list.append(wrap);
    pager(list,page,rows.length===30,load,message);
  }
  submit(f,"Lọc",()=>load(1));
  const orderId=new URLSearchParams(location.search).get("order");
  if (orderId && /^\d+$/.test(orderId)) {f.hidden=true;list.hidden=true;await edit(Number(orderId));}
  else await load(1);
  window.addEventListener("popstate",async()=>{
    const id=new URLSearchParams(location.search).get("order");
    if (id && /^\d+$/.test(id)) {
      try {await edit(Number(id));} catch(error) {errorAt(message,error);}
    } else {editor.hidden=true;f.hidden=false;list.hidden=false;await load(1);}
  });
  window.addEventListener("pageshow",async event=>{
    if (!event.persisted) return;
    const id=new URLSearchParams(location.search).get("order");
    try {
      if (id && /^\d+$/.test(id)) await edit(Number(id));
      else {editor.hidden=true;f.hidden=false;list.hidden=false;await load(1);}
    } catch(error) {errorAt(message,error);}
  });
}
async function reportView() {
  const f=form("Báo cáo doanh thu");
  f.className="admin-toolbar report-filter";
  const today=new Date();
  const date=d=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
  field(f,"start","Từ ngày",{type:"date",value:date(new Date(today.getFullYear(),today.getMonth(),1))});
  field(f,"end","Đến ngày",{type:"date",value:date(today)});
  field(f,"period","Kỳ",{choices:[["day","Ngày"],["month","Tháng"],["year","Năm"]]});
  const result=el("section",undefined,"report-results"); host.append(result);
  async function load(d) {
    const r=await api("admin/reports?"+new URLSearchParams(d));
    const revenue=r.revenue.reduce((sum,row)=>sum+Number(row.revenue),0);
    const completed=r.statuses.find(row=>row.status==="completed")?.n||0;
    const metrics=el("div",undefined,"admin-metrics");
    for(const [label,value] of [["Doanh thu hoàn tất",price(revenue)],
      ["Tổng đơn hàng",String(r.orders)],["Đơn hoàn tất",String(completed)]]) {
      const card=el("div",undefined,"admin-metric");
      card.append(el("span",label),el("strong",value));metrics.append(card);
    }
    result.replaceChildren(metrics);
    const chart=el("section",undefined,"admin-card");chart.append(el("h2","Doanh thu"));
    if(r.revenue.length) {
      const max=Math.max(1,...r.revenue.map(row=>Number(row.revenue)));
      const plot=el("div",undefined,"admin-chart");
      for(const row of r.revenue) {
        const column=el("div",undefined,"admin-chart-column"),bar=el("button",undefined,"admin-chart-bar");
        bar.type="button";bar.setAttribute("aria-label","Doanh thu "+row.period);
        bar.style.height=Math.max(3,Math.round(Number(row.revenue)/max*130))+"px";
        const amount=el("span",price(row.revenue),"chart-amount");amount.hidden=true;
        function showAmount() {
          const rect=bar.getBoundingClientRect();
          document.body.append(amount);
          amount.hidden=false;
          const width=amount.getBoundingClientRect().width;
          amount.style.left=Math.max(width/2+8,Math.min(innerWidth-width/2-8,rect.left+rect.width/2))+"px";
          amount.style.top=Math.max(8,rect.top-amount.offsetHeight-8)+"px";
        }
        const hideAmount=()=>{amount.hidden=true;amount.remove();};
        bar.addEventListener("mouseenter",showAmount);
        bar.addEventListener("mouseleave",hideAmount);
        bar.addEventListener("focus",showAmount);
        bar.addEventListener("blur",hideAmount);
        column.append(bar,el("small",row.period));plot.append(column);
      }
      chart.append(plot);
    } else chart.append(el("p","Chưa có doanh thu từ đơn hoàn tất trong khoảng này."));
    result.append(chart);
    const top=el("section",undefined,"admin-card admin-top-products");top.append(el("h2","Top 10 sản phẩm bán chạy"));
    if (r.top_products.length) {
      const ranking=el("ol",undefined,"sales-ranking");
      for (const [index,p] of r.top_products.slice(0,10).entries()) {
        const item=el("li"),rank=el("span",String(index+1),"sales-rank");
        const description=el("div",undefined,"sales-description");
        description.append(el("strong",p.name));
        item.append(rank,description,el("span",Number(p.quantity).toLocaleString("vi-VN")+" đã bán","sales-count"));
        ranking.append(item);
      }
      top.append(ranking);
    } else top.append(el("p","Chưa có sản phẩm bán ra trong khoảng này."));
    result.append(top);
  }
  submit(f,"Xem báo cáo",load); await load(valueOf(f));
}
async function init() {
  const me=await api("account");
  if (me.role!=="admin") throw new Error("Chức năng dành cho quản trị viên.");
  document.querySelector("#admin-nav").hidden=false;
  const view=new URLSearchParams(location.search).get("view") || "products";
  const render={products:productView,categories:categoryView,promotions:promotionView,orders:orderView,reports:reportView}[view];
  if (!render) throw new Error("Chức năng không tồn tại.");
  const labels={products:["Quản lý sản phẩm","Danh sách sản phẩm và tồn kho đang bán"],
    categories:["Danh mục sản phẩm","Quản lý danh mục sản phẩm"],
    promotions:["Quản lý khuyến mại","Tạo mã giảm giá, theo dõi lượt lưu và sử dụng"],
    orders:["Quản lý đơn hàng","Theo dõi và cập nhật trạng thái giao hàng"],
    reports:["Báo cáo doanh thu","Tổng quan hoạt động cửa hàng theo thời gian"]};
  setHead(...labels[view]);
  document.querySelector('#admin-nav a[href="?view='+view+'"]')?.setAttribute("aria-current","page");
  await render(); message.replaceChildren();
}
init().catch(e=>{
  if(e.status===401 || e.message==="Chức năng dành cho quản trị viên.") location.replace("index.html");
  else errorAt(message,e);
});
