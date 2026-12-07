(function(){
  const LS_URL="shogi_dojo_gas_url_v1",LS_ID="shogi_dojo_id_v1";
  const $=id=>document.getElementById(id);
  const sec=$("dojoSection"),urlIn=$("dojoGasUrl"),idIn=$("dojoIdInput"),stEl=$("dojoStatusText"),listEl=$("dojoGamesList");
  const origGrid=$("dojoBoardGrid"),gHandEl=$("dojoGoteHand"),sHandEl=$("dojoSenteHand"),titleEl=$("dojoViewerTitle"),stepEl=$("dojoStepLabel");
  if(!sec||!urlIn||!origGrid)return;

  let states=[],idx=0,rawKif="",cells=[],innerTag="",innerCls="",innerCss="";
  let currentTab="record",recordEls=[];
  let allGames=[],selectedMonth="ALL",isFlipped=false;

  const setSt=(m,err)=>{stEl.textContent=m;stEl.style.color=err?"#f87171":"#34d399";};
  const copyTxt=t=>(navigator.clipboard&&navigator.clipboard.writeText?navigator.clipboard.writeText(t):Promise.reject()).catch(()=>{const a=document.createElement("textarea");a.value=t;a.style.cssText="position:fixed;opacity:0";document.body.appendChild(a);a.select();try{document.execCommand("copy");}catch(e){}document.body.removeChild(a);});
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

  function saveCreds(u,d){
    try{localStorage.setItem(LS_URL,u);localStorage.setItem(LS_ID,d);}catch(e){}
    const maxAge="max-age=31536000;path=/;SameSite=Lax";
    document.cookie=LS_URL+"="+encodeURIComponent(u)+";"+maxAge;
    document.cookie=LS_ID+"="+encodeURIComponent(d)+";"+maxAge;
  }
  function loadCreds(){
    let u="",d="";
    try{u=localStorage.getItem(LS_URL)||"";d=localStorage.getItem(LS_ID)||"";}catch(e){}
    const ck=document.cookie.split(";").map(s=>s.trim());
    if(!u){const f=ck.find(s=>s.startsWith(LS_URL+"="));if(f)u=decodeURIComponent(f.split("=").slice(1).join("="));}
    if(!d){const f=ck.find(s=>s.startsWith(LS_ID+"="));if(f)d=decodeURIComponent(f.split("=").slice(1).join("="));}
    return{u:u.trim(),d:d.trim()};
  }

  function setupPageSwitcher(){
    recordEls=Array.from(document.body.children).filter(el=>el!==sec&&el.tagName!=="SCRIPT"&&el.tagName!=="STYLE"&&el.id!=="appPageNav");
    recordEls.forEach(el=>{el.dataset.prevDisplay=el.style.display;});
    const nav=document.createElement("div");
    nav.id="appPageNav";
    nav.style.cssText="position:sticky;top:0;z-index:900;background:#0b1120;border-bottom:1px solid #334155;padding:8px 12px;display:flex;align-items:center;justify-content:center;gap:10px;box-shadow:0 2px 10px rgba(0,0,0,0.45);";
    nav.innerHTML=
      '<button type="button" id="navBtnRecord" style="flex:1;max-width:240px;padding:9px 14px;border:none;border-radius:8px;font-weight:bold;font-size:0.92rem;cursor:pointer;transition:0.15s;">📷 棋譜記録</button>'+
      '<button type="button" id="navBtnDojo" style="flex:1;max-width:240px;padding:9px 14px;border:none;border-radius:8px;font-weight:bold;font-size:0.92rem;cursor:pointer;transition:0.15s;">🏯 将棋道場</button>';
    document.body.insertBefore(nav,document.body.firstChild);

    $("navBtnRecord").onclick=()=>switchTab("record",true);
    $("navBtnDojo").onclick=()=>switchTab("dojo",true);
    window.addEventListener("hashchange",()=>{
      const h=location.hash==="#dojo"?"dojo":"record";
      if(h!==currentTab)switchTab(h,false);
    });
  }

  function switchTab(tab,pushHash){
    const prevTab=currentTab;
    currentTab=tab;
    const isDojo=(tab==="dojo");
    if(isDojo){
      recordEls.forEach(el=>{
        if(prevTab!=="dojo")el.dataset.prevDisplay=el.style.display;
        el.style.display="none";
      });
      sec.style.display="block";
    }else{
      if(prevTab==="dojo"){
        recordEls.forEach(el=>{
          el.style.display=el.dataset.prevDisplay!==undefined?el.dataset.prevDisplay:"";
        });
      }
      sec.style.display="none";
    }

    const bRec=$("navBtnRecord"),bDojo=$("navBtnDojo");
    if(bRec&&bDojo){
      bRec.style.background=isDojo?"#1e293b":"#2563eb";
      bRec.style.color=isDojo?"#94a3b8":"#ffffff";
      bDojo.style.background=isDojo?"#d97706":"#1e293b";
      bDojo.style.color=isDojo?"#ffffff":"#94a3b8";
    }
    if(pushHash){
      try{history.replaceState(null,"",isDojo?"#dojo":"#record");}catch(e){}
    }
    window.scrollTo(0,0);
  }

  function setupCollapsibleConfig(){
    const inputGrid=urlIn.parentElement&&urlIn.parentElement.parentElement;
    if(!inputGrid)return;
    const bar=document.createElement("div");
    bar.id="dojoSavedBar";
    bar.style.cssText="display:none;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:8px 12px;margin-bottom:10px;background:#0f172a;border:1px solid #334155;border-radius:8px;font-size:0.85rem;";
    bar.innerHTML='<span id="dojoSavedSummary" style="color:#cbd5e1;"></span><button type="button" id="dojoEditCredsBtn" style="padding:5px 10px;border:1px solid #475569;border-radius:6px;background:#1e293b;color:#e2e8f0;font-size:0.8rem;cursor:pointer;">⚙️ URL・合言葉を変更</button>';
    inputGrid.parentNode.insertBefore(bar,inputGrid);

    $("dojoEditCredsBtn").onclick=()=>{
      const open=(inputGrid.style.display==="none");
      inputGrid.style.display=open?"grid":"none";
      $("dojoEditCredsBtn").textContent=open?"▲ 閉じる":"⚙️ URL・合言葉を変更";
    };
  }

  function updateCredsUI(collapseIfReady){
    const u=urlIn.value.trim(),d=idIn.value.trim();
    const inputGrid=urlIn.parentElement&&urlIn.parentElement.parentElement;
    const bar=$("dojoSavedBar"),sum=$("dojoSavedSummary");
    if(!inputGrid||!bar||!sum)return;
    if(u&&d){
      bar.style.display="flex";
      sum.textContent="🔒 保存済み（合言葉: "+d+"）";
      if(collapseIfReady){
        inputGrid.style.display="none";
        $("dojoEditCredsBtn").textContent="⚙️ URL・合言葉を変更";
      }
    }else{
      bar.style.display="none";
      inputGrid.style.display="grid";
    }
  }

  function setupMonthNav(){
    if(!listEl||$("dojoMonthNav"))return;
    const hdr=listEl.previousElementSibling;
    if(hdr&&hdr.textContent.includes("道場の投稿棋譜一覧")){
      hdr.id="dojoListHeading";
      hdr.textContent="📒 道場の投稿棋譜一覧";
    }
    const nav=document.createElement("div");
    nav.id="dojoMonthNav";
    nav.style.cssText="display:none;gap:6px;overflow-x:auto;padding-bottom:6px;margin-bottom:8px;-webkit-overflow-scrolling:touch;";
    listEl.parentNode.insertBefore(nav,listEl);
  }

  function getMonthKey(createdAt){
    const m=String(createdAt||"").match(/(\d{4})[\/\-](\d{1,2})/);
    if(!m)return"UNKNOWN";
    return m[1]+"-"+m[2].padStart(2,"0");
  }
  function formatMonthLabel(key){
    if(key==="ALL")return"すべて";
    if(key==="UNKNOWN")return"日付不明";
    const p=key.split("-");
    return p[0]+"年"+Number(p[1])+"月";
  }

  function renderGamesByMonth(keepCurrentSelection){
    setupMonthNav();
    const hdr=$("dojoListHeading");
    if(hdr)hdr.textContent="📒 道場の投稿棋譜一覧（全"+allGames.length+"局）";

    const nav=$("dojoMonthNav");
    if(!allGames.length){
      if(nav)nav.style.display="none";
      listEl.innerHTML='<div style="padding:12px;background:#0f172a;border-radius:8px;color:#94a3b8;font-size:0.85rem;">この合言葉の棋譜はまだ投稿されていません。</div>';
      return;
    }

    const monthOrder=[];
    const counts={};
    allGames.forEach(g=>{
      const k=getMonthKey(g.createdAt);
      if(!counts[k]){counts[k]=0;monthOrder.push(k);}
      counts[k]++;
    });

    if(!keepCurrentSelection||(selectedMonth!=="ALL"&&!counts[selectedMonth])){
      selectedMonth=monthOrder[0];
    }

    if(nav){
      nav.style.display="flex";
      nav.innerHTML="";
      const keys=monthOrder.concat(["ALL"]);
      keys.forEach(k=>{
        const btn=document.createElement("button");
        btn.type="button";
        const active=(selectedMonth===k);
        const cnt=(k==="ALL")?allGames.length:counts[k];
        btn.textContent=formatMonthLabel(k)+" ("+cnt+")";
        btn.style.cssText="padding:6px 11px;border-radius:999px;border:1px solid "+(active?"#d89e3a":"#334155")+";background:"+(active?"#d89e3a":"#1e293b")+";color:"+(active?"#111827":"#cbd5e1")+";font-weight:bold;font-size:0.8rem;cursor:pointer;white-space:nowrap;flex-shrink:0;";
        btn.onclick=()=>{selectedMonth=k;renderGamesByMonth(true);};
        nav.appendChild(btn);
      });
    }

    const filtered=(selectedMonth==="ALL")?allGames:allGames.filter(g=>getMonthKey(g.createdAt)===selectedMonth);
    listEl.innerHTML="";
    filtered.forEach(g=>{
      const c=document.createElement("div");
      c.style.cssText="padding:10px 12px;background:#0f172a;border:1px solid #334155;border-radius:8px;display:flex;justify-content:space-between;align-items:center;gap:8px;";
      c.innerHTML='<div><div style="font-size:0.9rem;font-weight:bold;color:#f8fafc;">▲'+esc(g.sente)+' vs △'+esc(g.gote)+'</div><div style="font-size:0.78rem;color:#94a3b8;">'+esc(g.createdAt)+' ・ 全'+(g.movesCount||0)+'手</div></div>';
      const b=document.createElement("button");
      b.type="button";b.textContent="盤面で並べる";
      b.style.cssText="padding:6px 10px;border:none;border-radius:6px;background:#d89e3a;color:#111827;font-weight:bold;font-size:0.8rem;cursor:pointer;white-space:nowrap;";
      b.onclick=()=>{rawKif=g.kif||"";states=parseKif(rawKif);idx=0;titleEl.textContent="▲"+g.sente+" vs △"+g.gote+"（"+g.createdAt+"）";draw();};
      const myDojoId=String((idIn&&idIn.value)||localStorage.getItem(LS_ID)||"").trim();const ownerDojoId=String(g.dojoId||g.dojo_id||g.userId||"").trim();c.appendChild(b);if(myDojoId&&ownerDojoId&&myDojoId===ownerDojoId){const delBtn=document.createElement("button");delBtn.type="button";delBtn.textContent="🗑️ 削除";delBtn.style.cssText="padding:6px 10px;margin-left:8px;border:none;border-radius:6px;background:#991b1b;color:#fff;font-size:0.8rem;font-weight:bold;cursor:pointer;";delBtn.onclick=async()=>{if(!confirm("この棋譜を道場から削除しますか？"))return;const u=(urlIn.value||"").trim(),d=(idIn.value||"").trim();delBtn.disabled=true;delBtn.textContent="削除中...";try{if(u){await fetch(u,{method:"POST",body:JSON.stringify({action:"delete",dojoId:d,id:g.id||g.row||"",createdAt:g.createdAt||g.date||g.timestamp||"",title:g.title||"",sente:g.sente||"",gote:g.gote||"",kif:g.kif||""})});}c.remove();if(typeof loadGames==="function")loadGames(true);}catch(e){alert("削除エラー: "+e.message);delBtn.disabled=false;delBtn.textContent="🗑️ 削除";}};c.appendChild(delBtn);}listEl.appendChild(c);
    });
  }

  function applyCompactLayout(){
    sec.style.margin="10px auto 16px";
    sec.style.padding="12px 14px";
    if(listEl)listEl.style.maxHeight="340px";
    const card=origGrid.parentElement;
    if(card)card.style.padding="10px 12px";
    if(titleEl){titleEl.style.fontSize="0.88rem";titleEl.style.marginBottom="4px";}
    if(gHandEl){gHandEl.style.maxWidth="310px";gHandEl.style.margin="0 auto 4px";gHandEl.style.fontSize="0.78rem";}
    if(sHandEl){sHandEl.style.maxWidth="310px";sHandEl.style.margin="4px auto 0";sHandEl.style.fontSize="0.78rem";}
    const ctrl=stepEl&&stepEl.parentElement;
    if(ctrl){ctrl.style.marginTop="6px";ctrl.style.flexWrap="wrap";}
  }

  function setupFlipButton(){
    const copyBtn=$("dojoCopyLoadedKif");
    if(!copyBtn||$("dojoFlipBoardBtn"))return;
    const btn=document.createElement("button");
    btn.type="button";
    btn.id="dojoFlipBoardBtn";
    btn.textContent="🔄 反転";
    btn.style.cssText="padding:6px 10px;border:1px solid #475569;border-radius:6px;background:#1e293b;color:#f8fafc;font-weight:bold;font-size:0.8rem;cursor:pointer;white-space:nowrap;";
    btn.onclick=()=>{
      isFlipped=!isFlipped;
      btn.textContent=isFlipped?"🔄 反転中":"🔄 反転";
      btn.style.background=isFlipped?"#d89e3a":"#1e293b";
      btn.style.color=isFlipped?"#111827":"#f8fafc";
      btn.style.borderColor=isFlipped?"#d89e3a":"#475569";
      draw();
    };
    copyBtn.parentNode.insertBefore(btn,copyBtn);
  }

  function cloneMainBoard(){
    applyCompactLayout();
    let found=null,foundCells=null;
    for(const el of document.querySelectorAll("div,table,tbody")){
      if(el.closest("#dojoSection"))continue;
      const kids=el.tagName==="TABLE"?Array.from(el.querySelectorAll("td")):Array.from(el.children);
      if(kids.length===81){
        const txt=el.textContent||"";
        if(txt.includes("玉")||txt.includes("王")||txt.includes("飛")||txt.includes("歩")){found=el;foundCells=kids;break;}
      }
    }
    if(found&&foundCells){
      const cloned=found.cloneNode(true);
      cloned.removeAttribute("id");
      cloned.querySelectorAll("[id]").forEach(n=>n.removeAttribute("id"));
      cloned.style.width="100%";
      cloned.style.maxWidth="min(310px, 42vh)";
      cloned.style.margin="0 auto";
      cloned.style.boxSizing="border-box";
      origGrid.replaceWith(cloned);
      cells=cloned.tagName==="TABLE"?Array.from(cloned.querySelectorAll("td")):Array.from(cloned.children);
      cells.forEach(c=>{c.dataset.origBg=c.style.backgroundColor||"";c.style.fontSize="clamp(13px, 2.1vw, 18px)";});
      const smp=cells[0]&&cells[0].firstElementChild;
      if(smp){innerTag=smp.tagName.toLowerCase();innerCls=smp.className;innerCss=smp.style.cssText;}
      return;
    }
    origGrid.style.cssText="display:grid;grid-template-columns:repeat(9,1fr);grid-template-rows:repeat(9,1fr);aspect-ratio:9/9.8;width:100%;max-width:min(310px, 42vh);margin:0 auto;background:#d89e3a;border:2px solid #4a3210;";
    origGrid.innerHTML="";cells=[];
    for(let i=0;i<81;i++){
      const d=document.createElement("div");
      d.style.cssText="border:1px solid #4a3210;display:flex;align-items:center;justify-content:center;font-weight:bold;font-size:1.1rem;color:#111;";
      d.dataset.origBg="";origGrid.appendChild(d);cells.push(d);
    }
  }

  function getKif(){
    for(const t of document.querySelectorAll("textarea")){if(!t.closest("#dojoSection")){const v=(t.value||"").trim();if(v&&!v.includes("ここに棋譜が自動記録されます"))return v;}}
    for(const e of document.querySelectorAll("pre,div")){if(!e.closest("#dojoSection")&&!e.children.length){const v=(e.textContent||"").trim();if(v.includes("手数----指手")||/^\s*1\s+[▲△１-９1-9]/.test(v))return v;}}
    return "";
  }
  function getNames(){
    let s="",g="";
    for(const i of document.querySelectorAll("input")){if(i.closest("#dojoSection"))continue;const p=i.placeholder||"";if(p.includes("先手"))s=i.value.trim();if(p.includes("後手"))g=i.value.trim();}
    return{sente:s||"先手",gote:g||"後手"};
  }

  async function loadGames(keepMonth){
    const u=urlIn.value.trim(),d=idIn.value.trim();
    if(!u||!d)return setSt("GAS URL と合言葉を入力してください",true);
    saveCreds(u,d);
    setSt("道場の棋譜を読み込み中...",false);
    try{
      const r=await fetch(u+(u.includes("?")?"&":"?")+"dojoId="+encodeURIComponent(d));
      const j=await r.json();
      if(!j.ok)return setSt("読み込みエラー: "+(j.error||"不明"),true);
      allGames=j.games||[];
      renderGamesByMonth(Boolean(keepMonth));
      setSt("更新完了（全"+allGames.length+"局）",false);
    }catch(e){setSt("通信エラー: URLとアクセス権限を確認してください",true);}
  }

  async function postKif(){
    const u=urlIn.value.trim(),d=idIn.value.trim();
    if(!u||!d)return setSt("先に GAS URL と合言葉を入力してください",true);
    saveCreds(u,d);
    const kif=getKif();
    if(!kif)return setSt("投稿できる棋譜がまだ記録されていません",true);
    const nm=getNames(),cnt=kif.split(/\r?\n/).filter(l=>/^\s*\d+\s+/.test(l)).length;
    setSt("道場に棋譜を送信中...",false);
    try{
      const r=await fetch(u,{method:"POST",body:JSON.stringify({dojoId:d,sente:nm.sente,gote:nm.gote,movesCount:cnt,kif:kif})});
      const j=await r.json();
      if(!j.ok)return setSt("投稿エラー: "+(j.error||"不明"),true);
      setSt("✅ 道場に棋譜を投稿しました！",false);
      loadGames(false);
    }catch(e){setSt("送信エラー: ネット接続とURLを確認してください",true);}
  }

  const FW={"１":1,"２":2,"３":3,"４":4,"５":5,"６":6,"７":7,"８":8,"９":9,"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9};
  const KN={"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9,"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9};
  const PR={"歩":"と","香":"杏","桂":"圭","銀":"全","角":"馬","飛":"龍"};
  const DM={"と":"歩","杏":"香","成香":"香","圭":"桂","成桂":"桂","全":"銀","成銀":"銀","馬":"角","龍":"飛","竜":"飛"};
  function initSt(){
    const b=Array.from({length:9},()=>Array(9).fill(null)),bk=["香","桂","銀","金","玉","金","銀","桂","香"];
    for(let x=0;x<9;x++){b[0][x]={p:bk[x],s:1};b[2][x]={p:"歩",s:1};b[6][x]={p:"歩",s:0};b[8][x]={p:bk[x],s:0};}
    b[1][1]={p:"飛",s:1};b[1][7]={p:"角",s:1};b[7][7]={p:"飛",s:0};b[7][1]={p:"角",s:0};
    return{b,h:[{},{}],to:null};
  }
  const clSt=s=>({b:s.b.map(r=>r.map(c=>c?{p:c.p,s:c.s}:null)),h:[Object.assign({},s.h[0]),Object.assign({},s.h[1])],to:s.to?[s.to[0],s.to[1]]:null});
  function parseKif(kif){
    const out=[initSt()];let cur=clSt(out[0]),prev=null;
    for(const line of kif.split(/\r?\n/)){
      const m=line.match(/^\s*(\d+)\s+([^\s(]+(?:\s+[^\s(]+)?)(?:\((\d)(\d)\))?/);
      if(!m)continue;
      const n=Number(m[1]);let bd=m[2].replace(/\s+/g,"");
      if(/^(投了|中断|千日手|持将棋|詰み|切れ負け)/.test(bd))break;
      let side=(n%2===1)?0:1;
      if(bd[0]==="▲"||bd[0]==="☗"){side=0;bd=bd.slice(1);}else if(bd[0]==="△"||bd[0]==="☖"){side=1;bd=bd.slice(1);}
      let tf,tr,rest;
      if(bd[0]==="同"){if(!prev)continue;tf=prev[0];tr=prev[1];rest=bd.slice(1);}else{tf=FW[bd[0]];tr=KN[bd[1]];rest=bd.slice(2);}
      if(!tf||!tr)continue;
      const drop=rest.includes("打"),prom=!drop&&rest.endsWith("成");
      let pc=rest.replace(/打$/,"").replace(/成$/,"");
      if(pc==="竜")pc="龍";if(pc==="成香")pc="杏";if(pc==="成桂")pc="圭";if(pc==="成銀")pc="全";if(pc==="王")pc="玉";
      const nx=clSt(cur),ri=tr-1,ci=9-tf;
      if(drop){const bs=DM[pc]||pc;if(nx.h[side][bs]>0)nx.h[side][bs]--;nx.b[ri][ci]={p:bs,s:side};}
      else if(m[3]&&m[4]){
        const fri=Number(m[4])-1,fci=9-Number(m[3]),mv=nx.b[fri][fci]||{p:pc,s:side};
        nx.b[fri][fci]=null;
        const tg=nx.b[ri][ci];
        if(tg&&tg.s!==side){const cb=DM[tg.p]||tg.p;nx.h[side][cb]=(nx.h[side][cb]||0)+1;}
        nx.b[ri][ci]={p:prom?(PR[mv.p]||mv.p):mv.p,s:side};
      }
      prev=[tf,tr];nx.to=[ri,ci];out.push(nx);cur=nx;
    }
    return out;
  }
  const fmtH=h=>["飛","角","金","銀","桂","香","歩"].map(p=>h[p]>0?p+(h[p]>1?h[p]:""):"").filter(Boolean).join(" ")||"なし";
  function draw(){
    if(!states.length)states=[initSt()];
    const st=states[idx];
    for(let r=0;r<9;r++)for(let c=0;c<9;c++){
      const cell=cells[r*9+c];if(!cell)continue;
      const br=isFlipped?8-r:r,bc=isFlipped?8-c:c;
      const last=st.to&&st.to[0]===br&&st.to[1]===bc;
      cell.style.backgroundColor=last?"rgba(255,245,157,0.75)":(cell.dataset.origBg||"");
      const pc=st.b[br][bc];
      const rot=pc?((isFlipped?pc.s===0:pc.s===1)?"rotate(180deg)":"none"):"none";
      if(innerTag){
        if(pc){
          let el=cell.firstElementChild;
          if(!el){el=document.createElement(innerTag);cell.innerHTML="";cell.appendChild(el);}
          el.className=innerCls;el.style.cssText=innerCss;
          el.style.fontSize="clamp(13px, 2.1vw, 18px)";
          el.textContent=pc.p;
          el.style.transform=rot;
        }else{cell.innerHTML="";}
      }else{
        cell.textContent=pc?pc.p:"";
        cell.style.transform=rot;
      }
    }
    if(isFlipped){
      gHandEl.textContent="▲先手 持駒: "+fmtH(st.h[0]);
      sHandEl.textContent="△後手 持駒: "+fmtH(st.h[1]);
    }else{
      gHandEl.textContent="△後手 持駒: "+fmtH(st.h[1]);
      sHandEl.textContent="▲先手 持駒: "+fmtH(st.h[0]);
    }
    stepEl.textContent=idx+" / "+(states.length-1)+" 手";
  }

  const onAutoSave=()=>{
    saveCreds(urlIn.value.trim(),idIn.value.trim());
    updateCredsUI(false);
  };
  urlIn.addEventListener("input",onAutoSave);
  idIn.addEventListener("input",onAutoSave);

  $("dojoSaveConfigBtn").onclick=()=>{
    saveCreds(urlIn.value.trim(),idIn.value.trim());
    updateCredsUI(true);
    setSt("設定を自動保存しました",false);
    loadGames(false);
  };
  $("dojoPostKifBtn").onclick=postKif;
  $("dojoRefreshBtn").onclick=()=>loadGames(true);
  $("dojoCopyInviteBtn").onclick=()=>{
    const u=urlIn.value.trim(),d=idIn.value.trim();
    if(!u||!d)return setSt("URLと合言葉を入力してからコピーしてください",true);
    saveCreds(u,d);
    copyTxt(location.origin+location.pathname+"?dojo="+encodeURIComponent(d)+"&gas="+encodeURIComponent(u)+"#dojo").then(()=>setSt("🔗 仲間用の招待URLをコピーしました！",false));
  };
  $("dojoStepFirst").onclick=()=>{idx=0;draw();};
  $("dojoStepPrev").onclick=()=>{if(idx>0){idx--;draw();}};
  $("dojoStepNext").onclick=()=>{if(idx<states.length-1){idx++;draw();}};
  $("dojoStepLast").onclick=()=>{idx=states.length-1;draw();};
  $("dojoCopyLoadedKif").onclick=()=>{if(rawKif)copyTxt(rawKif).then(()=>setSt("表示中の棋譜をコピーしました",false));};

  cloneMainBoard();
  setupFlipButton();
  draw();
  setupCollapsibleConfig();
  setupMonthNav();
  setupPageSwitcher();

  const saved=loadCreds();
  const qp=new URLSearchParams(location.search);
  const finalUrl=(qp.get("gas")||saved.u).trim();
  const finalId=(qp.get("dojo")||saved.d).trim();
  urlIn.value=finalUrl;
  idIn.value=finalId;
  if(finalUrl||finalId)saveCreds(finalUrl,finalId);
  updateCredsUI(true);

  if(finalUrl&&finalId){
    setSt("接続準備OK（合言葉: "+finalId+"）",false);
    loadGames(false);
  }
  const startTab=(location.hash==="#dojo"||(qp.get("dojo")&&qp.get("gas")))?"dojo":"record";
  switchTab(startTab,false);

  let smartUiSimpleMode = true;

  function initSmartGameUI() {
    const style = document.createElement("style");
    style.textContent = "#phaseBadge, .phase-badge { display: none !important; }";
    document.head.appendChild(style);

    const pb = document.getElementById("phaseBadge");
    if (pb) pb.style.setProperty("display", "none", "important");

    const turnInfo = document.getElementById("turnInfo");
    if (turnInfo && !document.getElementById("smartPhaseBar")) {
      const bar = document.createElement("div");
      bar.id = "smartPhaseBar";
      bar.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;margin:6px 0;padding:6px 10px;border-radius:8px;background:#0f172a;border:1px solid #334155;font-size:0.78rem;color:#e2e8f0;";

      const statusTxt = document.createElement("span");
      statusTxt.id = "smartPhaseText";
      statusTxt.style.cssText = "font-weight:bold;color:#38bdf8;";
      statusTxt.textContent = "🟢 対局前";

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.id = "smartUiToggleBtn";
      toggleBtn.textContent = "すっきり表示: ON";
      toggleBtn.style.cssText = "padding:3px 8px;border:1px solid #475569;border-radius:6px;background:#1e293b;color:#cbd5e1;font-size:0.72rem;cursor:pointer;white-space:nowrap;";
      toggleBtn.onclick = () => {
        smartUiSimpleMode = !smartUiSimpleMode;
        toggleBtn.textContent = smartUiSimpleMode ? "すっきり表示: ON" : "すっきり表示: OFF";
        toggleBtn.style.borderColor = smartUiSimpleMode ? "#38bdf8" : "#475569";
        applySmartUiVisibility();
      };

      bar.appendChild(statusTxt);
      bar.appendChild(toggleBtn);
      turnInfo.parentNode.insertBefore(bar, turnInfo);
    }

    setInterval(applySmartUiVisibility, 350);
    applySmartUiVisibility();
  }

  function setBtnVisible(id, show) {
    const el = document.getElementById(id);
    if (!el) return;
    if (!el.dataset.origDisplay) {
      const cs = window.getComputedStyle(el).display;
      el.dataset.origDisplay = (cs && cs !== "none") ? cs : "inline-block";
    }
    el.style.display = show ? el.dataset.origDisplay : "none";
  }

  function applySmartUiVisibility() {
    const pb = document.getElementById("phaseBadge");
    if (pb) pb.style.setProperty("display", "none", "important");

    const ids = ["btnInitManual", "btnStepManual", "btnUndo", "btnVerifyBoard", "btnEndGame", "btnOpenReview", "btnCopyKif", "btnDownloadKif"];
    const statusTxt = document.getElementById("smartPhaseText");

    if (!smartUiSimpleMode) {
      ids.forEach(id => setBtnVisible(id, true));
      if (statusTxt) statusTxt.textContent = "⚙️ 全ボタン表示中";
      return;
    }

    const endBtn = document.getElementById("btnEndGame");
    const raw = typeof getKif === "function" ? getKif() : "";
    const moveRe = /^\s*\d+[\s.．:：]+(?:[▲△☗☖]|[１-９1-9]|同)/;
    const moveCount = String(raw || "").split(/\r?\n/).filter(l => moveRe.test(l)).length;
    const isPlaying = endBtn && !endBtn.disabled;
    const isFinished = (!isPlaying) && moveCount > 0;

    if (isPlaying) {
      setBtnVisible("btnInitManual", false);
      setBtnVisible("btnStepManual", true);
      setBtnVisible("btnUndo", true);
      setBtnVisible("btnVerifyBoard", true);
      setBtnVisible("btnEndGame", true);
      setBtnVisible("btnOpenReview", false);
      setBtnVisible("btnCopyKif", false);
      setBtnVisible("btnDownloadKif", false);

      const senpou = (typeof detectSenpou === "function" && moveCount >= 3) ? " ｜ ⚔️ " + detectSenpou(raw) : "";
      if (statusTxt) {
        statusTxt.style.color = "#4ade80";
        statusTxt.textContent = "🔥 対局中（" + moveCount + "手目" + senpou + "）";
      }
    } else if (isFinished) {
      setBtnVisible("btnInitManual", true);
      setBtnVisible("btnStepManual", false);
      setBtnVisible("btnUndo", false);
      setBtnVisible("btnVerifyBoard", false);
      setBtnVisible("btnEndGame", false);
      setBtnVisible("btnOpenReview", true);
      setBtnVisible("btnCopyKif", true);
      setBtnVisible("btnDownloadKif", true);

      const senpou = typeof detectSenpou === "function" ? " ｜ ⚔️ " + detectSenpou(raw) : "";
      if (statusTxt) {
        statusTxt.style.color = "#fbbf24";
        statusTxt.textContent = "🏁 終局（全" + moveCount + "手" + senpou + "）";
      }
    } else {
      setBtnVisible("btnInitManual", true);
      setBtnVisible("btnStepManual", false);
      setBtnVisible("btnUndo", false);
      setBtnVisible("btnVerifyBoard", false);
      setBtnVisible("btnEndGame", false);
      setBtnVisible("btnOpenReview", false);
      setBtnVisible("btnCopyKif", false);
      setBtnVisible("btnDownloadKif", false);

      if (statusTxt) {
        statusTxt.style.color = "#38bdf8";
        statusTxt.textContent = "🟢 対局前：盤面を映して「開始局面にセット」";
      }
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initSmartGameUI);
  } else {
    initSmartGameUI();
  }
  
})();


;(function() {
  function updateDropQuickFixBar() {
    const anchor = document.getElementById("smartPhaseBar") || document.getElementById("turnInfo");
    if (!anchor) return;
    let bar = document.getElementById("dropQuickFixBar");
    const info = typeof window.getLastDropQuickOptions === "function" ? window.getLastDropQuickOptions() : null;
    if (!info || !info.alts || !info.alts.length) {
      if (bar) bar.style.display = "none";
      return;
    }
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "dropQuickFixBar";
      bar.style.cssText = "display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:4px 0;padding:6px 10px;border-radius:8px;background:#1e1b4b;border:1px solid #6366f1;font-size:0.78rem;color:#e0e7ff;";
      anchor.parentNode.insertBefore(bar, anchor.nextSibling);
    }
    const sig = info.alts.map(a => a.label).join("|");
    if (bar.dataset.sig === sig && bar.style.display === "flex") return;
    bar.dataset.sig = sig;
    bar.innerHTML = "";
    const lbl = document.createElement("span");
    lbl.style.cssText = "font-weight:bold;color:#a5b4fc;";
    lbl.textContent = "⚡ 駒打ち誤認なら1タップ修正:";
    bar.appendChild(lbl);
    info.alts.forEach(a => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = a.label;
      b.style.cssText = "padding:4px 9px;border:none;border-radius:6px;background:#4f46e5;color:#fff;font-size:0.76rem;font-weight:bold;cursor:pointer;";
      b.onclick = () => {
        if (typeof window.replaceLastDropPiece === "function") {
          window.replaceLastDropPiece(a.piece);
          bar.style.display = "none";
        }
      };
      bar.appendChild(b);
    });
    bar.style.display = "flex";
  }
  setInterval(updateDropQuickFixBar, 400);
})();


;(function() {
  function toggleCamDebugBox(hide) {
    const ids = ["turnInfo", "motionInfo", "threshInfo"];
    ids.forEach(id => {
      const el = document.getElementById(id);
      if (!el) return;
      el.style.display = hide ? "none" : "";
      const p = el.parentElement;
      if (p && p.id !== "smartPhaseBar" && p.tagName === "DIV") {
        const txt = (p.textContent || "").trim();
        if (/手番|マス変化|突出1位|1位:/.test(txt) && txt.length < 180) {
          p.style.display = hide ? "none" : "";
        }
      }
    });
    document.querySelectorAll("div, p, span").forEach(el => {
      if (el.closest("#smartPhaseBar") || el.closest("#dojoSection")) return;
      if (el.children.length > 4) return;
      const t = (el.textContent || "").trim();
      if (/^(手番\s*[:：]|マス変化|突出1位\s*[:：]|1位\s*[:：])/.test(t) && t.length < 120) {
        el.style.display = hide ? "none" : "";
      }
    });
  }
  setInterval(() => {
    const simple = (typeof smartUiSimpleMode === "undefined") ? true : !!smartUiSimpleMode;
    toggleCamDebugBox(simple);
  }, 350);
})();
