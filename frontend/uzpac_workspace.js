(function(){"use strict";if(window.__uzpacProWorkspaceLoaded)return;window.__uzpacProWorkspaceLoaded=true;
var MODULES=[
{id:"home",section:"top",uz:"Bosh sahifa",en:"Overview",icon:"⌂"},
{id:"sources",section:"sources",uz:"Ochiq manbalar",en:"Open data sources",icon:"↗"},
{id:"analysis",section:"analysis",uz:"Ilmiy tahlil",en:"Analysis studio",icon:"◈"},
{id:"map",section:"map",uz:"GIS xaritasi",en:"GIS workspace",icon:"⌖"},
{id:"proxies",section:"proxies",uz:"Proksi dalillari",en:"Proxy evidence",icon:"◉"},
{id:"compare",section:"compare",uz:"Vohalar taqqoslanishi",en:"Oasis comparison",icon:"⇄"},
{id:"audit",section:"audit",uz:"Ilmiy validatsiya",en:"Scientific validation",icon:"✓"},
{id:"export",section:"export",uz:"Hisobotlar",en:"Reports",icon:"⇩"}];
function lang(){return typeof currentLang!=="undefined"&&currentLang==="en"?"en":"uz"}
function t(uz,en){return lang()==="en"?en:uz}
function localizeSidebar(){var english=lang()==="en";document.querySelectorAll("#uzpSidebar .sb-link span,#uzpSidebar .sb-section-label").forEach(function(el){if(!el.dataset.uzpBilingualLabel)el.dataset.uzpBilingualLabel=el.textContent.trim();var parts=el.dataset.uzpBilingualLabel.split(/\s*\/\s*/);if(parts.length>1)el.textContent=english?parts.slice(1).join(" / "):parts[0]})}
function enhanceSidebarIcons(){var paths={sources:"M4 4h16v16H4z M8 8h8 M8 12h8 M8 16h5",methodology:"M9 3h6 M10 3v5l-4 8a3 3 0 0 0 3 5h6a3 3 0 0 0 3-5l-4-8V3 M8 15h8",siteinfo:"M12 16v-4 M12 8h.01 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",top:"M3 10.5 12 3l9 7.5 M5 9v12h14V9 M9 21v-7h6v7",analysis:"M4 19V5 M4 19h16 M7 15l4-5 3 3 5-7",map:"M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15",proxies:"M4 19h16 M6 16l3-5 3 2 4-8 2 3",compare:"M4 7h15 M15 3l4 4-4 4 M20 17H5 M9 13l-4 4 4 4",audit:"M9 12l2 2 4-5 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0",export:"M12 3v12 M7 10l5 5 5-5 M4 20h16"};document.querySelectorAll("#uzpSidebar .sb-link").forEach(function(btn){if(btn.querySelector("svg.sb-icon"))return;var raw=btn.getAttribute("onclick")||"",key=raw.split("'")[1]||"analysis";var span=btn.querySelector("span");if(!span)return;Array.prototype.slice.call(btn.childNodes).forEach(function(n){if(n!==span&&n.nodeType===3)n.textContent=""});var svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("class","sb-icon");svg.setAttribute("aria-hidden","true");var path=document.createElementNS("http://www.w3.org/2000/svg","path");path.setAttribute("d",paths[key]||paths.analysis);svg.appendChild(path);btn.insertBefore(svg,span)})}
function node(tag,cls,content){var n=document.createElement(tag);if(cls)n.className=cls;if(content!==undefined)n.textContent=content;return n}
function setActive(section){document.querySelectorAll("#uzpSidebar .sb-link[data-uzp-section]").forEach(function(b){if(b.dataset.uzpSection===section)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")})}
function setTitle(section){var m=MODULES.find(function(x){return x.section===section})||MODULES[0];var h=document.querySelector(".uzp-topbar-title");if(h)h.textContent=m[lang()]}
function closeMobile(){if(window.matchMedia&&window.matchMedia("(max-width:960px)").matches&&typeof window.uzpCloseAllSidebars==="function")window.uzpCloseAllSidebars()}
function go(section){if(section==="top"){if(typeof window.showWelcome==="function")window.showWelcome();window.scrollTo({top:0,behavior:"smooth"})}else if(typeof window.uzpNavTo==="function")window.uzpNavTo(section);setActive(section);setTitle(section);closeMobile()}
function overview(){var welcome=document.getElementById("welcomeView");if(!welcome||welcome.querySelector(".uzp-workspace-overview"))return;var panel=node("section","uzp-workspace-overview");panel.setAttribute("aria-label","Research workspace overview");var intro=node("div","uzp-overview-intro");intro.appendChild(node("span","uzp-overview-kicker","UZPAC · RESEARCH WORKSPACE"));intro.appendChild(node("h2","",t("Tadqiqot ish maydoni","Research workspace")));intro.appendChild(node("p","",t("Arxeologik obyektlar, paleoiqlim proksilari, hisoblashlar va ilmiy validatsiya uchun yagona ish muhiti. Har bir modul mavjud ma’lumot va API imkoniyatlari asosida ishlaydi.","A unified environment for archaeological sites, paleoclimate proxies, analysis and scientific validation. Each module uses currently available data and API capabilities.")));var actions=node("div","uzp-overview-actions");actions.appendChild(node("h3","",t("Tezkor ishga o‘tish","Quick access")));var grid=node("div","uzp-quick-grid");MODULES.filter(function(m){return m.id!=="home"}).forEach(function(m){var b=node("button","uzp-quick-link");b.type="button";var ico=node("span","",m.icon);ico.setAttribute("aria-hidden","true");b.appendChild(ico);b.appendChild(node("span","",m[lang()]));b.addEventListener("click",function(){go(m.section)});grid.appendChild(b)});actions.appendChild(grid);panel.appendChild(intro);panel.appendChild(actions);var hero=welcome.querySelector(".hero");var actions=welcome.querySelector(".uzp-home-sources-action");var anchor=actions?(actions.nextElementSibling||actions):hero;if(anchor&&anchor.parentNode)anchor.parentNode.insertBefore(panel,anchor.nextSibling);else welcome.insertBefore(panel,welcome.firstChild)}
function topbar(main){var bar=node("header","uzp-topbar");bar.setAttribute("role","banner");var menu=document.getElementById("uzpSidebarToggle");if(menu)bar.appendChild(menu);var heading=node("div","uzp-topbar-heading");heading.appendChild(node("span","uzp-topbar-eyebrow","UZPAC / SCIENTIFIC PLATFORM"));heading.appendChild(node("strong","uzp-topbar-title",t("Bosh sahifa","Overview")));bar.appendChild(heading);var wrap=node("div","uzp-global-search");var input=document.createElement("input");input.type="search";input.id="uzpWorkspaceSearch";input.placeholder=t("Modulni qidirish…","Find a workspace module…");input.setAttribute("aria-label",t("Modulni qidirish","Search workspace modules"));input.autocomplete="off";wrap.appendChild(input);wrap.appendChild(node("span","uzp-search-hint","/"));bar.appendChild(wrap);var actions=node("div","uzp-topbar-actions");actions.appendChild(node("span","uzp-topbar-status",t("Ilmiy nazorat faol","Scientific controls active")));var lang=document.getElementById("btnLangUz");if(lang&&lang.parentElement)actions.appendChild(lang.parentElement);bar.appendChild(actions);main.insertBefore(bar,main.firstChild);input.addEventListener("input",function(){var q=input.value.trim().toLocaleLowerCase();document.querySelectorAll("#uzpSidebar .sb-link[data-uzp-section]").forEach(function(b){b.hidden=!!q&&b.textContent.toLocaleLowerCase().indexOf(q)===-1})});input.addEventListener("keydown",function(e){if(e.key==="Enter"){var b=document.querySelector("#uzpSidebar .sb-link[data-uzp-section]:not([hidden])");if(b)b.click()}});document.addEventListener("keydown",function(e){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();input.focus()}if(e.key==="Escape"&&document.activeElement===input){input.value="";input.dispatchEvent(new Event("input"))}})}

function makeWordmark(el){if(!el||el.dataset.uzpWordmark==="1")return;el.textContent="";el.classList.add("uzp-brand-wordmark");var uz=node("span","uzp-brand-uz","Uz"),pac=node("span","uzp-brand-pac","PaC");el.appendChild(uz);el.appendChild(pac);el.setAttribute("aria-label","UzPaC");el.dataset.uzpWordmark="1"}
function addHeroIllustration(hero){
 if(!hero||hero.querySelector(".uzp-hero-illustration"))return;
 var wrap=node("div","uzp-hero-illustration");wrap.setAttribute("aria-hidden","true");
 var svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 560 330");svg.setAttribute("preserveAspectRatio","xMidYMax meet");
 function shape(tag,attrs,cls){var el=document.createElementNS("http://www.w3.org/2000/svg",tag);Object.keys(attrs).forEach(function(k){el.setAttribute(k,attrs[k])});if(cls)el.setAttribute("class",cls);svg.appendChild(el);return el}
 shape("path",{d:"M0 210 105 85 168 152 255 40 345 160 420 82 560 218 560 330 0 330"},"uzp-mountain-back");
 shape("path",{d:"M0 250 95 170 160 214 255 125 340 215 420 155 560 250 560 330 0 330"},"uzp-mountain-front");
 shape("path",{d:"M0 288 Q145 250 265 278 T560 270 L560 330 L0 330Z"},"uzp-ground");
 /* Central Asian historic city silhouette: fortress wall, gate and minaret */
 shape("path",{d:"M90 275 L90 220 L122 220 L122 198 L150 198 L150 218 L183 218 L183 180 L205 180 L205 218 L245 218 L245 194 L278 194 L278 218 L316 218 L316 202 L348 202 L348 218 L390 218 L390 275Z"},"uzp-heritage-dark");
 shape("path",{d:"M184 218 L184 165 Q194 143 205 165 L205 218Z"},"uzp-heritage");
 shape("path",{d:"M180 166 L194 144 L209 166Z"},"uzp-heritage-dark");
 shape("path",{d:"M263 218 L263 150 Q279 116 295 150 L295 218Z"},"uzp-heritage");
 shape("path",{d:"M258 151 Q279 104 300 151Z"},"uzp-heritage-dark");
 shape("path",{d:"M269 174 L289 174 L289 218 L269 218Z"},"uzp-window");
 shape("path",{d:"M106 221 L106 199 Q122 181 138 199 L138 221Z"},"uzp-heritage");
 shape("path",{d:"M230 275 L230 245 Q250 215 270 245 L270 275Z"},"uzp-window");
 shape("path",{d:"M313 275 L313 243 Q332 220 351 243 L351 275Z"},"uzp-window");
 shape("path",{d:"M80 277 H408 M98 231 H382"},"uzp-line");
 shape("path",{d:"M0 302 Q145 285 275 301 T560 292"},"uzp-line");
 wrap.appendChild(svg);hero.insertBefore(wrap,hero.firstChild);
}
function addSupplementaryFeatureCards(){
 var grid=document.querySelector("#welcomeView .feat-grid");if(!grid||grid.dataset.uzpExpanded==="1")return;
 function card(icon,title,desc){var c=node("div","feat-card uzp-feature-extra");c.appendChild(node("span","uzp-feature-icon",icon));c.appendChild(node("h4","",title));c.appendChild(node("p","",desc));grid.appendChild(c)}
 card("⌖",t("GIS va makoniy tahlil","GIS and spatial analysis"),t("Yodgorliklarning geografik joylashuvi va voha-vodiylar kesimidagi taqsimotini xaritada ko‘rish.","Explore archaeological site locations and their distribution across oasis and valley regions on the map."));
 card("◉",t("Ilmiy manbalar va kelib chiqish","Scientific sources and provenance"),t("Proksi arxivlari, ma’lumot manbalari, qamrov va cheklovlarni alohida ko‘rib chiqish.","Inspect proxy archives, source records, coverage and limitations separately."));
 grid.dataset.uzpExpanded="1";
}

function applyVisualIdentity(){
 var sidebarBrand=document.querySelector("#uzpSidebar .sb-brand");makeWordmark(sidebarBrand);
 var hero=document.querySelector("#welcomeView .hero");
 addHeroIllustration(hero);addSupplementaryFeatureCards();
 if(hero&&!hero.querySelector(".uzp-hero-brand")){
  var brand=node("div","uzp-hero-brand");var logo=node("span","");makeWordmark(logo);brand.appendChild(logo);
  brand.appendChild(node("span","uzp-hero-brand-note",t("Paleoiqlim · Agroekologiya · Arxeologiya","Paleoclimate · Agroecology · Archaeology")));
  var badge=hero.querySelector(".hero-badge");hero.insertBefore(brand,badge||hero.firstChild);
 }
 var headings=document.querySelectorAll(".uzp-app-main .card h2,.uzp-app-main .card h3,.uzp-app-main .card h4,#analysisView .header h1,#sourcesView .header h1,#sourceSingleView .header h1,#welcomeView .feat-card h4");
 var tone=0;headings.forEach(function(h){if(h.classList.contains("uzp-heading-band"))return;h.classList.add("uzp-heading-band");h.dataset.uzpTone=String(tone%4);tone++});
}
function installSidebarControl(){
 var toggle=document.getElementById("uzpSidebarToggle"),shell=document.querySelector(".uzp-app-shell"),sidebar=document.getElementById("uzpSidebar"),backdrop=document.getElementById("uzpSidebarBackdrop");
 if(!toggle||!shell||toggle.dataset.uzpControl==="1")return;
 toggle.removeAttribute("onclick");toggle.textContent="";
 var svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");
 var triangle=document.createElementNS("http://www.w3.org/2000/svg","polygon");triangle.setAttribute("points","6,3 19,12 6,21");svg.appendChild(triangle);toggle.appendChild(svg);
 function mobile(){return window.matchMedia&&window.matchMedia("(max-width:960px)").matches}
 function sync(){var expanded=mobile()?sidebar.classList.contains("open"):!shell.classList.contains("uzp-sidebar-collapsed");toggle.setAttribute("aria-expanded",expanded?"true":"false");toggle.setAttribute("aria-label",expanded?t("Yon menyuni yig‘ish","Collapse navigation"):t("Yon menyuni ochish","Expand navigation"));if(backdrop)backdrop.setAttribute("aria-hidden",backdrop.classList.contains("open")?"false":"true")}
 toggle.addEventListener("click",function(){
  if(mobile()){var open=sidebar.classList.toggle("open");if(backdrop)backdrop.classList.toggle("open",open)}
  else{shell.classList.toggle("uzp-sidebar-collapsed")}
  sync();
 });
 if(backdrop){backdrop.addEventListener("click",function(){sidebar.classList.remove("open");backdrop.classList.remove("open");sync()})}
 window.addEventListener("resize",function(){if(!mobile()){sidebar.classList.remove("open");if(backdrop)backdrop.classList.remove("open")}sync()});
 sync();toggle.dataset.uzpControl="1";
}

async function collectModuleReportPayload(module){
 var root=document.getElementById("analysisView"),header=document.getElementById("uzpModulePageHeader");
 if(!root||!header)throw new Error("Analysis workspace is not open.");
 var cards=Array.prototype.slice.call(root.querySelectorAll(".card, #uzpaleoclim-map-card")).filter(function(card){
  if(card.classList.contains("uzp-route-hidden"))return false;
  if(window.getComputedStyle(card).display==="none"||!card.getClientRects().length)return false;
  var parent=card.parentElement.closest(".card");
  return !parent||parent.classList.contains("uzp-route-hidden")||window.getComputedStyle(parent).display==="none";
 });
 var sections=[];
 cards.forEach(function(card,index){
  var clone=card.cloneNode(true),tables=[],links=[];
  clone.querySelectorAll("table").forEach(function(table){
   var rows=Array.prototype.slice.call(table.rows).slice(0,1001).map(function(row){
    return Array.prototype.slice.call(row.cells).slice(0,16).map(function(cell){return (cell.innerText||cell.textContent||"").trim().slice(0,2000)});
   });
   if(rows.length)tables.push(rows);
  });
  clone.querySelectorAll("a[href]").forEach(function(a){
   var href=a.href||"",label=(a.innerText||a.textContent||"").trim();
   if(/^https?:\/\//i.test(href))links.push({label:label||href,url:href});
  });
  clone.querySelectorAll("table,button,input,select,textarea,script,style,.no-print").forEach(function(el){el.remove()});
  var heading=clone.querySelector("h2,h3,h4"),title=heading?(heading.innerText||heading.textContent||"").trim():"";
  var text=(clone.innerText||clone.textContent||"").replace(/\n{3,}/g,"\n\n").trim();
  if(text||tables.length||links.length)sections.push({heading:title||("Section "+(index+1)),text:text.slice(0,60000),tables:tables,links:links.slice(0,100)});
 });
 var context=[];
 function addField(id,label){
  var field=document.getElementById(id);
  if(!field)return;
  var value=field.value;
  if(value!==undefined&&String(value).trim()!=="")context.push(label+": "+String(value).trim());
 }
 if(module==="site-analysis"){
  addField("siteName",lang()==="en"?"Site":"Yodgorlik");
  addField("lat",lang()==="en"?"Latitude":"Kenglik");
  addField("lon",lang()==="en"?"Longitude":"Uzunlik");
  addField("start",lang()==="en"?"Start year":"Boshlanish yili");
  addField("end",lang()==="en"?"End year":"Tugash yili");
  addField("step",lang()==="en"?"Step (years)":"Qadam (yil)");
 }
 if(["site-analysis","proxy-evidence","oasis-comparison"].indexOf(module)!==-1){
  if(module!=="site-analysis"){
   addField("startYear",lang()==="en"?"Start year":"Boshlanish yili");
   addField("endYear",lang()==="en"?"End year":"Tugash yili");
  }
 }
 if(module==="oasis-comparison"){
  addField("cmpRegionFilter",lang()==="en"?"Region filter":"Hudud filtri");
  addField("cmpRegionMode",lang()==="en"?"Comparison mode":"Taqqoslash rejimi");
  var selected=document.getElementById("selectedChips");
  if(selected&&(selected.innerText||"").trim())context.push((lang()==="en"?"Selected sites":"Tanlangan yodgorliklar")+": "+selected.innerText.trim());
 }
 if(context.length)sections.unshift({heading:lang()==="en"?"Selected analysis context":"Tanlangan tahlil parametrlari",text:context.join("\n"),tables:[],links:[]});
 if(module==="site-analysis"){
  try{
   var passportResponse=await fetch("/api/site_registry",{cache:"no-store"});
   if(!passportResponse.ok)throw new Error("HTTP "+passportResponse.status);
   var passportRegistry=await passportResponse.json();
   var passportSites=Array.isArray(passportRegistry.sites)?passportRegistry.sites:[];
   var passportRegions=passportRegistry.regions&&Array.isArray(passportRegistry.regions.regions)?passportRegistry.regions.regions:[];
   var selectedName=(document.getElementById("siteName")||{}).value||"";
   var normalizedName=function(value){return String(value||"").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();};
   var selectedLat=Number((document.getElementById("lat")||{}).value),selectedLon=Number((document.getElementById("lon")||{}).value);
   var selectedIsAfrosiyob=/afrosiyob|afrasiyab/.test(normalizedName(selectedName))
    ||(Number.isFinite(selectedLat)&&Number.isFinite(selectedLon)&&Math.abs(selectedLat-39.67)<=0.02&&Math.abs(selectedLon-66.99)<=0.02);
   if(selectedIsAfrosiyob){
    var site=passportSites.find(function(item){return item.site_id==="uzpac_site_004";});
    if(!site)throw new Error("Canonical site record uzpac_site_004 was not returned.");
    var region=passportRegions.find(function(item){return item.id==="samarkand_zarafshan";});
    var regionName=region&&region.name?(region.name[lang()]||region.name.en||region.name.uz):"Samarqand vohasi — Zarafshon vodiysi";
    var chronology=site.occupation_chronology||{status:"unresolved",phases:[]};
    var phaseRows=[[lang()==="en"?"Chronological claim":"Xronologik da’vo",lang()==="en"?"Date / status":"Sana / holat"]];
    (Array.isArray(chronology.phases)?chronology.phases:[]).forEach(function(phase){
     var range=phase.date_range||{},dateText=range.precision||((range.start!==undefined&&range.end!==undefined)?String(range.start)+"–"+String(range.end)+" "+String(range.convention||""):"date not bounded");
     phaseRows.push([String(phase.label||"Unlabelled phase"),dateText+"; "+String(phase.status||"not reported")]);
    });
    if(phaseRows.length===1)phaseRows.push([lang()==="en"?"No documented bounded phase":"Hozircha chegaralangan hujjatlashtirilgan bosqich yo‘q","NOT_REPORTED"]);
    var passportRows=[
     [lang()==="en"?"Passport field":"Pasport maydoni",lang()==="en"?"Verified registry value":"Reyestrdagi tasdiqlangan qiymat"],
     [lang()==="en"?"Canonical site ID":"Kanonik yodgorlik ID",String(site.site_id||"NOT_REPORTED")],
     [lang()==="en"?"Site":"Yodgorlik",String(site.name||"Afrosiyob (Samarqand)")],
     [lang()==="en"?"Coordinates":"Koordinatalar",String(site.lat)+"°N, "+String(site.lon)+"°E"],
     [lang()==="en"?"Geographic unit":"Geografik birlik",String(regionName)],
     [lang()==="en"?"Geographic classification":"Geografik tasnif",String((site.geography||{}).status||"unassigned")+"; "+String((site.geography||{}).citation_status||"unverified")],
     [lang()==="en"?"Occupation chronology status":"Mashg‘ulot xronologiyasi holati",String(chronology.status||"unresolved")]
    ];
    var links=[],geographySource=(site.geography||{}).source||{};
    if(geographySource.url)links.push({label:"UNESCO — Samarkand: Crossroad of Cultures",url:geographySource.url});
    (Array.isArray(chronology.phases)?chronology.phases:[]).forEach(function(phase){if(phase.source&&phase.source.url)links.push({label:String(phase.source.reference||phase.label||"Chronology source"),url:phase.source.url});});
    var passportText=lang()==="en"
     ?"The canonical registry confirms site identity and Samarkand–Zarafshan oasis association. Overall occupation chronology status: "+String(chronology.status||"unresolved")+". Only explicitly documented registry phases are listed; no 300–400 CE occupation interval is inferred."
     :"Kanonik reyestr yodgorlik identifikatsiyasi va Samarqand–Zarafshon vohasi bilan bog‘liqligini tasdiqlaydi. Umumiy mashg‘ulot xronologiyasi holati: "+String(chronology.status||"unresolved")+". Faqat reyestrda ochiq hujjatlashtirilgan bosqichlar keltiriladi; 300–400 milodiy yil oralig‘i avtomatik ravishda mashg‘ulot davri deb olinmaydi.";
    var startYear=Number((document.getElementById("start")||{}).value),endYear=Number((document.getElementById("end")||{}).value);
    if(Number.isFinite(startYear)&&Number.isFinite(endYear)&&Math.min(startYear,endYear)<=400&&Math.max(startYear,endYear)>=300){
     passportText+="\n\n"+(lang()==="en"?"Chronological interpretation for 300–400 CE: ":"300–400 milodiy yil davri uchun xronologik izoh: ")+(lang()==="en"
      ?"The Afrasiab I–IV ceramic periodization belongs to the pre-Common Era: Afrasiab I (6th–4th c. BCE), Afrasiab II–III (4th–2nd c. BCE), and Afrasiab IV (2nd–1st c. BCE); it must not label 300–400 CE. For the 4th–5th c. CE, the archaeological synthesis describes contraction of the occupied area at Afrasiab. At the wider Sogdiana scale, Chionite-linked changes are placed in the second half of the 4th c.; Kidarites are dated after 437 CE and fall outside 300–400 CE. These are regional historical contexts, not proof of a site-specific Xionite/Kidarite occupation phase or an urbanization boom at Afrosiyob."
      :"Afrasiab I–IV sopol davrlashtirishi miloddan avvalgi davrga tegishli: Afrasiab I (mil. avv. VI–IV asrlar), Afrasiab II–III (mil. avv. IV–II asrlar), Afrasiab IV (mil. avv. II–I asrlar); bu davr nomlarini 300–400 milodiy yilga qo‘llash mumkin emas. Milodiy IV–V asrlar uchun arxeologik umumlashtirish Afrosiyobning egallangan hududi qisqarganini qayd etadi. Kengroq So‘g‘diyona miqyosida Xionitlar bilan bog‘liq o‘zgarishlar IV asrning ikkinchi yarmiga qo‘yiladi; Kidaritlar esa 437-yildan keyin sanalanadi va 300–400 davridan tashqarida qoladi. Bular mintaqaviy tarixiy kontekst bo‘lib, Afrosiyobning o‘zida Xionit/Kidaritlar hukmronligi yoki urbanizatsiya kuchayganini isbotlamaydi."));
     links.push(
      {label:"Lerner 2010 — Afrasiab I–IV ceramic chronology",url:"https://journals.ur.edu.pl/anabasis/article/download/10125/9178/19109"},
      {label:"Encyclopaedia Iranica — Afrasiab archaeological site",url:"https://www.iranicaonline.org/articles/afrasiab-turanian-king/afrasiab-the-ruined-site/"},
      {label:"Encyclopaedia Iranica — Sogdiana history and archaeology",url:"https://www.iranicaonline.org/articles/sogdiana-iii-history-and-archaeology/"}
     );
    }
    sections.unshift({heading:lang()==="en"?"Afrosiyob archaeological passport":"Afrosiyob arxeologik pasporti",text:passportText,tables:[passportRows,phaseRows],links:links});
   }
  }catch(error){
   if(/afrosiyob|afrasiyab/.test(String((document.getElementById("siteName")||{}).value||"").toLowerCase())){
    sections.unshift({heading:lang()==="en"?"Afrosiyob archaeological passport unavailable":"Afrosiyob arxeologik pasporti mavjud emas",text:(lang()==="en"?"The canonical site registry could not be retrieved. No chronology or regional classification was inferred: ":"Kanonik yodgorliklar reyestrini olib bo‘lmadi. Xronologiya yoki hududiy tasnif taxmin qilinmadi: ")+(error.message||String(error)),tables:[],links:[]});
   }
  }
 }
 if(module==="site-map"){
  try{
   var registryResponse=await fetch("/api/site_registry",{cache:"no-store"});
   if(!registryResponse.ok)throw new Error("HTTP "+registryResponse.status);
   var registry=await registryResponse.json(),sites=Array.isArray(registry.sites)?registry.sites:[];
   var siteValue=function(value){if(value===null||value===undefined||value==="")return "NOT_REPORTED";if(typeof value==="object"){var candidate=value.uz||value.en||value.name||value.id||value;return typeof candidate==="object"?JSON.stringify(candidate):String(candidate)}return String(value)};
   var siteRows=[[lang()==="en"?"Site ID":"Yodgorlik ID",lang()==="en"?"Site name":"Yodgorlik nomi",lang()==="en"?"Latitude":"Kenglik",lang()==="en"?"Longitude":"Uzunlik",lang()==="en"?"Region / oasis":"Hudud / voha"]];
   sites.forEach(function(site){
    siteRows.push([
     siteValue(site.id||site.site_id||site.code),
     siteValue(site.name||site.site_name),
     siteValue(site.lat),
     siteValue(site.lon),
     siteValue(site.region||site.oasis||site.geo_unit)
    ]);
   });
   sections.unshift({heading:lang()==="en"?"Archaeological site registry":"Arxeologik yodgorliklar reyestri",text:(lang()==="en"?"Registry records: ":"Reyestr yozuvlari: ")+sites.length+". "+(lang()==="en"?"Missing coordinates and region assignments remain explicitly unreported.":"Koordinatalari yoki hududiy biriktirilishi yo‘q yozuvlar ko‘rsatilmagan holatda saqlanadi."),tables:[siteRows],links:[]});
  }catch(error){
   sections.unshift({heading:lang()==="en"?"Site registry availability":"Yodgorliklar reyestri holati",text:(lang()==="en"?"The site registry could not be retrieved at PDF generation time: ":"PDF yaratilayotgan paytda yodgorliklar reyestrini olish imkoni bo‘lmadi: ")+(error.message||String(error)),tables:[],links:[]});
  }
 }
 if(!sections.length)throw new Error(lang()==="en"?"There is no report content in this workspace yet.":"Ushbu oynada hozircha PDF uchun mazmun mavjud emas.");
 return {
  module:module,
  title:(header.querySelector("#uzpModulePageTitle")||{}).textContent||"UzPaC analysis report",
  language:lang(),
  generated_at:new Date().toISOString(),
  sections:sections
 };
}
async function exportCurrentModulePdf(module,button){
 if(!button||button.disabled)return;
 var status=document.getElementById("uzpModulePdfStatus");
 if(button.dataset.downloadUrl){
  window.location.assign(button.dataset.downloadUrl);
  return;
 }
 var reportRevision=window.__uzpWorkspaceRevision||0;
 button.disabled=true;
 button.textContent=lang()==="en"?"Generating PDF…":"PDF yaratilmoqda…";
 if(status)status.textContent="";
 try{
  var payload=await collectModuleReportPayload(module);
  var response=await fetch("/api/workspace_reports",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload),cache:"no-store"});
  var data=await response.json();
  if(!response.ok||!data.ok)throw new Error(data.message||("HTTP "+response.status));
  var currentHeader=document.getElementById("uzpModulePageHeader");
  if(!currentHeader||currentHeader.dataset.module!==module)return;
  if((window.__uzpWorkspaceRevision||0)!==reportRevision){button.textContent=lang()==="en"?"Create PDF report":"PDF hisobot yaratish";if(status)status.textContent=lang()==="en"?"Analysis changed while the PDF was being prepared. Create it again.":"PDF tayyorlanayotgan paytda tahlil o‘zgardi. Qaytadan yarating.";return;}
  button.dataset.reportId=data.report_id;
  button.dataset.downloadUrl=data.download_url;
  button.textContent=lang()==="en"?"Download PDF":"PDF yuklab olish";
  if(status)status.textContent=lang()==="en"?"PDF created. Click again to download the generated file.":"PDF yaratildi. Tayyor faylni yuklab olish uchun tugmani yana bosing.";
 }catch(error){
  button.textContent=lang()==="en"?"Create PDF report":"PDF hisobot yaratish";
  if(status)status.textContent=(lang()==="en"?"PDF generation failed: ":"PDF yaratishda xato: ")+(error.message||String(error));
 }finally{button.disabled=false;}
}
window.uzpExportCurrentModulePdf=exportCurrentModulePdf;

function invalidateCurrentWorkspacePdf(){
 window.__uzpWorkspaceRevision=(window.__uzpWorkspaceRevision||0)+1;
 var button=document.getElementById("uzpModulePdfButton"),status=document.getElementById("uzpModulePdfStatus");
 if(!button||!button.dataset.downloadUrl)return;
 delete button.dataset.reportId;delete button.dataset.downloadUrl;
 button.textContent=lang()==="en"?"Create PDF report":"PDF hisobot yaratish";
 if(status)status.textContent=lang()==="en"?"Analysis changed; create a fresh PDF.":"Tahlil ma’lumotlari yangilandi; yangi PDF yarating.";
}
function observeWorkspaceReportChanges(){
 var root=document.getElementById("analysisView");
 if(!root||root.dataset.uzpPdfObserver==="1"||typeof MutationObserver==="undefined")return;
 new MutationObserver(function(records){
  var changed=records.some(function(record){
   var target=record.target&&record.target.nodeType===1?record.target:record.target&&record.target.parentElement;
   return target&&!target.closest("#uzpModulePageHeader");
  });
  if(changed)invalidateCurrentWorkspacePdf();
 }).observe(root,{childList:true,subtree:true,characterData:true});
 root.addEventListener("input",invalidateCurrentWorkspacePdf);
 root.addEventListener("change",invalidateCurrentWorkspacePdf);
 ["btnLangUz","btnLangEn"].forEach(function(id){var langButton=document.getElementById(id);if(langButton)langButton.addEventListener("click",invalidateCurrentWorkspacePdf)});
 root.dataset.uzpPdfObserver="1";
}


function installReadinessExplainer(){
 var panel=document.getElementById("calculationReadinessPanel");
 if(!panel||panel.dataset.uzpExplainer==="1")return;
 panel.dataset.uzpExplainer="1";
 var box=node("section","uzp-readiness-explainer");
 box.id="uzpReadinessHumanExplanation";
 function render(){
  var raw=(panel.innerText||panel.textContent||"").trim();
  if(!raw){box.remove();return;}
  box.textContent="";
  box.appendChild(node("h3","",t("Nega bu holat ko‘rsatildi?","Why this readiness status?")));
  box.appendChild(node("p","",t("Quyidagi sabablar readiness tekshiruvi qaytargan blocker va formula diagnostikalaridan olinadi. BLOCKED holati yashirin qaror emas: har bir sabab alohida ko‘rsatilishi kerak.","The reasons below are taken from the readiness engine's blocker and formula-diagnostic output. BLOCKED is not an unexplained decision: each returned reason is shown separately.")));
  var lines=raw.split(/\r?\n/).map(function(x){return x.trim()}).filter(Boolean);
  var b=lines.findIndex(function(x){return /^(BLOCKERS|TO‘SIQLAR|TOSHIQLAR)\s*:/i.test(x)});
  var f=lines.findIndex(function(x){return /FORMULA DIAGNOSTICS|FORMULA DIAGNOSTIKASI/i.test(x)});
  var blockers=b>=0?lines.slice(b+1,f>=0?f:lines.length).filter(function(x){return /^[•*-]\s*/.test(x)}):[];
  var diagnostics=f>=0?lines.slice(f+1).filter(function(x){return x.indexOf("|")>=0}):[];
  if(blockers.length){
   box.appendChild(node("h4","",t("Hisoblashni to‘xtatgan sabablar","Blocking reasons")));
   var list=node("ul","");
   blockers.forEach(function(line){list.appendChild(node("li","",line.replace(/^[•*-]\s*/,"")));});
   box.appendChild(list);
  } else box.appendChild(node("p","",t("API javobida alohida BLOCKERS ro‘yxati topilmadi. Yuqoridagi xom diagnostika natijasini tekshiring.","No explicit BLOCKERS list was returned by the API. Review the raw diagnostic output above.")));
  if(diagnostics.length){
   box.appendChild(node("h4","",t("Formula bo‘yicha diagnostika","Formula diagnostics")));
   var table=document.createElement("table"),thead=document.createElement("thead"),tr=document.createElement("tr");
   [t("Formula ID","Formula ID"),t("Holat","Status"),t("Ruxsat","Permission"),t("Topilma","Finding")].forEach(function(label){tr.appendChild(node("th","",label))});
   thead.appendChild(tr);table.appendChild(thead);
   var tbody=document.createElement("tbody");
   diagnostics.forEach(function(line){var cells=line.replace(/^[•*-]\s*/,"").split("|").map(function(v){return v.trim()});var row=document.createElement("tr");while(cells.length<4)cells.push("");cells.slice(0,4).forEach(function(value){row.appendChild(node("td","",value))});tbody.appendChild(row)});
   table.appendChild(tbody);box.appendChild(table);
  }
  if(!box.parentNode)panel.parentNode.insertBefore(box,panel.nextSibling);
 }
 var observer=new MutationObserver(render);
 observer.observe(panel,{childList:true,subtree:true,characterData:true});
 render();
}
function installMapViewportRefresh(){
 function refresh(){
  var map=document.getElementById("uzpaleoclim-leaflet-map");
  if(!map||!map.getClientRects().length)return;
  if(typeof window.uzpInvalidateMainMap==="function")window.uzpInvalidateMainMap();
 }
 document.addEventListener("click",function(event){
  if(event.target.closest("#uzpSidebar .sb-link")||event.target.closest("#uzpaleoclim-map-card summary")){
   window.setTimeout(refresh,120);window.setTimeout(refresh,420);
  }
 });
 window.addEventListener("resize",function(){window.setTimeout(refresh,100)});
}
function init(){var sidebar=document.getElementById("uzpSidebar"),toggle=document.getElementById("uzpSidebarToggle"),backdrop=document.getElementById("uzpSidebarBackdrop"),drawer=document.getElementById("uzpInfoDrawerCard");if(!sidebar)return;MODULES.forEach(function(m){var b=Array.prototype.find.call(document.querySelectorAll("#uzpSidebar .sb-link"),function(x){return x.getAttribute("onclick")&&x.getAttribute("onclick").indexOf("uzpNavTo('"+m.section+"')")!==-1});if(b){b.dataset.uzpSection=m.section;b.addEventListener("click",function(){setActive(m.section);setTitle(m.section)})}});var previousNav=window.uzpNavTo;window.uzpNavTo=function(section){if(section==="top"){if(typeof window.showWelcome==="function")window.showWelcome();window.scrollTo({top:0,behavior:"smooth"});}else if(typeof previousNav==="function"){previousNav(section);}setActive(section);setTitle(section);closeMobile()};var shell=node("div","uzp-app-shell"),main=node("main","uzp-app-main");document.body.classList.add("uzp-pro-workspace");var keep=new Set([sidebar,toggle,backdrop,drawer]);Array.prototype.slice.call(document.body.childNodes).forEach(function(n){if(!keep.has(n))main.appendChild(n)});shell.appendChild(sidebar);shell.appendChild(main);document.body.appendChild(shell);topbar(main);overview();var footer=node("footer","uzp-app-footer");footer.appendChild(node("span","",t("UzPaC · Paleoiqlim va arxeologik tadqiqotlar","UzPaC · Paleoclimate and archaeological research")));footer.appendChild(node("span","",t("Manba va hisoblash cheklovlari natijalar bilan birga ko‘rsatiladi","Evidence and calculation limitations remain visible")));main.appendChild(footer);if(toggle)toggle.setAttribute("aria-label",t("Yon menyuni ochish","Open navigation"));if(backdrop)backdrop.addEventListener("click",closeMobile);["btnLangUz","btnLangEn"].forEach(function(id){var b=document.getElementById(id);if(b)b.addEventListener("click",function(){setTimeout(function(){var en=lang()==="en";document.getElementById("btnLangUz")?.classList.toggle("active",!en);document.getElementById("btnLangEn")?.classList.toggle("active",en);localizeSidebar();setTitle(document.querySelector("#uzpSidebar .sb-link[aria-current=page]")?.dataset.uzpSection||"top")},50)})});enhanceSidebarIcons();localizeSidebar();applyVisualIdentity();installSidebarControl();observeWorkspaceReportChanges();var originalOpenAnalysis=window.openAnalysis;if(typeof originalOpenAnalysis==="function"&&!window.__uzpacOpenAnalysisWrapped){window.openAnalysis=function(){originalOpenAnalysis.apply(this,arguments);if(!window.__uzpacModuleRouting&&typeof window.uzpNavTo==="function")window.uzpNavTo("analysis")};window.__uzpacOpenAnalysisWrapped=true;}setActive("top");setTitle("top");var en=lang()==="en";document.getElementById("btnLangUz")?.classList.toggle("active",!en);document.getElementById("btnLangEn")?.classList.toggle("active",en)}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",function(){init();installReadinessExplainer();installMapViewportRefresh();},{once:true});else{init();installReadinessExplainer();installMapViewportRefresh();}
})();