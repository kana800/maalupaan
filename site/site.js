/* site.js — common code for index + feed + diary (single source; templates load this) */

const TIME_BUCKETS=[
  {label:"Morning",  icon:"", test:h=>h!==null&&h>=6 &&h<12},
  {label:"Afternoon",icon:"",  test:h=>h!==null&&h>=12&&h<17},
  {label:"Evening",  icon:"", test:h=>h!==null&&h>=17&&h<21},
  {label:"Night",    icon:"", test:h=>h!==null&&(h>=21||h<6)},
];

function parseHour(s){
  if(!s||s==="TBA")return null;
  const t=s.match(/(\d+)(?::(\d+))?\s*(AM|PM)?/i);
  if(!t)return null;
  let h=parseInt(t[1]);
  if(t[3]&&t[3].toUpperCase()==="PM"&&h<12)h+=12;
  if(t[3]&&t[3].toUpperCase()==="AM"&&h===12)h=0;
  return h;
}

function dayMonth(iso){const d=new Date(iso+"T00:00:00");return{day:d.getDate(),mon:d.toLocaleString("en",{month:"short"}).toUpperCase()};}

function dateStampHTML(e){
  const s=dayMonth(e.date);
  if(!e.dateEnd||e.dateEnd===e.date)
    return `<span class="date-stamp-day">${s.day}</span><span class="date-stamp-mon">${s.mon}</span>`;
  const en=dayMonth(e.dateEnd);
  if(s.mon===en.mon)
    return `<span class="date-stamp-day">${s.day}–${en.day}</span><span class="date-stamp-mon">${s.mon}</span>`;
  return `<span class="date-stamp-day date-stamp-sm">${s.day} ${s.mon}</span><span class="date-stamp-range-sep">–</span><span class="date-stamp-day date-stamp-sm">${en.day} ${en.mon}</span>`;
}

function esc(s){return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}

/* ponytail: the design is greyscale + one accent, so per-category palettes are gone.
   Kept as a Proxy returning [bg, fg] for ANY key so existing CAT_PALETTES[cat]
   lookups in the templates keep working untouched. */
const CAT_PALETTES=new Proxy({},{get:()=>["#1F1F1F","#3C3C39"]});

function placeholderHTML(emoji,cat){const[bg,fg]=CAT_PALETTES[cat]||["#F1F0EB","#7E8693"];return`<div class="card-img-placeholder" style="background:${bg};color:${fg}">${emoji}</div>`;}

function imgTag(e){
  if(e.image){
    return `<img src="${esc(e.image)}" alt="${esc(e.title)}" loading="lazy"
      onerror="this.style.display='none';this.nextElementSibling.style.display='flex'" />
      <div class="card-img-placeholder" style="display:none;background:${(CAT_PALETTES[e.category]||['#F1F0EB'])[0]}">${e.imageEmoji||'📅'}</div>`;
  }
  return placeholderHTML(e.imageEmoji||"📅",e.category);
}

const PRICE_LOC_LABELS={Free:"Free",Paid:"Paid",TBA:"TBA",Limited:"Limited",Outdoor:"Outdoor",Online:"Online"};

function priceLocBadges(e,mode){
  const cats=e.categories||[];
  return Object.keys(PRICE_LOC_LABELS).filter(c=>cats.includes(c)).map(c=>{
    const key=c.toLowerCase();
    return mode==="badge"
      ? `<span class="badge badge-${key}">${PRICE_LOC_LABELS[c]}</span>`
      : `<span class="diary-tag ${key}">${PRICE_LOC_LABELS[c]}</span>`;
  }).join("");
}

/* Theme. The <head> script sets data-theme before first paint; this only flips it.
   No stored choice = follow the OS, so a light-mode visitor never gets a dark flash. */
function toggleTheme(){
  var d=document.documentElement;
  var t=d.dataset.theme==="light"?"dark":"light";
  d.dataset.theme=t;
  try{localStorage.setItem("theme",t);}catch(e){}
}

/* Minutes-since-midnight from "6:30 PM" / "12:00 AM". null if absent or TBA. */
function _minsOfDay(s){
  if(!s||String(s).trim().toUpperCase()==="TBA")return null;
  const t=String(s).match(/(\d+)(?::(\d+))?\s*(AM|PM)?/i);
  if(!t)return null;
  let h=parseInt(t[1]),m=t[2]?parseInt(t[2]):0;
  const ap=(t[3]||"").toUpperCase();
  if(ap==="PM"&&h<12)h+=12;
  if(ap==="AM"&&h===12)h=0;
  return h*60+m;
}

function isEnded(e){
  const now=new Date();
  const today=now.toISOString().slice(0,10);
  const endDate=e.dateEnd||e.date;
  if(endDate<today)return true;
  if(endDate!==today)return false;

  const startMin=_minsOfDay(e.time), endMin=_minsOfDay(e.timeEnd);
  let mins;
  if(endMin!==null){
    mins=endMin;
    // "2:00 PM – 12:00 AM" runs past midnight, so the end is on the NEXT day.
    // Without this the event reads as Ended from 00:00, before it even starts.
    if(startMin!==null&&endMin<=startMin)mins+=1440;
  } else if(startMin!==null){
    mins=startMin+180;            // only a start time: assume ~3hr
  } else return false;            // no usable time: never auto-end

  const evEnd=new Date(); evEnd.setHours(0,0,0,0); evEnd.setMinutes(mins);
  return now>evEnd;
}

function badges(e){
  let h=`<span class="badge badge-cat">${esc(e.category)}</span>`;
  if(isEnded(e))h+=`<span class="badge badge-ended">Ended</span>`;
  h+=priceLocBadges(e,"badge");
  return h;
}

function _shareWhatsApp(id, evt){
  evt.stopPropagation();
  const e=EVENTS.find(x=>x.id===id); if(!e) return;
  const parts=[
    e.title,
    '',
    e.dateLabel ? `${e.dateLabel}${e.time ? ' · '+e.time : ''}` : '',
    e.location  ? e.location : '',
    e.link&&e.link!=='#' ? e.link : '',
    `🐟🍞`
  ].filter((l,i)=>i<2||l).join('\n');
  window.open(`https://wa.me/?text=${encodeURIComponent(parts)}`,'_blank');
}

function dateRangeLabel(e){
  if(!e.dateEnd||e.dateEnd===e.date) return null;
  const fmt=iso=>{const d=new Date(iso+"T00:00:00");return d.getDate()+" "+d.toLocaleString("en",{month:"short"});};
  return fmt(e.date)+" – "+fmt(e.dateEnd);
}

function regMeta(e){
  if(!e.registrationRequired) return "";
  const today=new Date().toISOString().slice(0,10);
  const closed=e.registrationDeadline&&e.registrationDeadline<today;
  if(closed) return `<span class="diary-meta-item reg-closed"><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>Registration closed</span>`;
  const dl=e.registrationDeadline?` · by ${new Date(e.registrationDeadline+"T00:00:00").toLocaleString("en",{month:"short",day:"numeric"})}`:"";
  return `<span class="diary-meta-item reg-required"><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>Registration Required${dl}</span>`;
}

function regBtn(e){
  if(!e.registrationRequired) return "";
  const today=new Date().toISOString().slice(0,10);
  if(e.registrationDeadline&&e.registrationDeadline<today) return "";
  const href=e.registrationLink||(e.link&&e.link!=="#"?e.link:null);
  if(!href) return "";
  return `<a class="card-act diary-act card-act-register" href="${esc(href)}" target="_blank" rel="noopener" title="Registration required" onclick="event.stopPropagation()"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg><span class="diary-act-label">Register</span></a>`;
}

function observeReveal(){
  const obs=new IntersectionObserver((es)=>{
    es.forEach((e,i)=>{if(e.isIntersecting){setTimeout(()=>e.target.classList.add("visible"),i*55);obs.unobserve(e.target);}});
  },{threshold:0.06});
  document.querySelectorAll(".reveal:not(.visible)").forEach(el=>obs.observe(el));
}

function saveHidden(){localStorage.setItem("maalupaan_hidden",JSON.stringify([...hiddenIds]));}

function hideEvent(id,evt){evt.stopPropagation();hiddenIds.add(id);saveHidden();render();renderHidden();}

function toggleHiddenSection(){
  hiddenSectionOpen=!hiddenSectionOpen;
  document.getElementById("hidden-events-grid").style.display=hiddenSectionOpen?"":"none";
  document.getElementById("hidden-tab").style.borderColor=hiddenSectionOpen?"var(--accent)":"";
  document.getElementById("hidden-tab").style.color=hiddenSectionOpen?"var(--accent)":"";
}

const _CAL_REGISTRY = {};

function _registerCal(evts) { evts.forEach(e => { if(e.id) _CAL_REGISTRY[e.id]=e; }); }

function _fmtGCalDate(dateStr, timeStr, end) {
  if (!dateStr) return "";
  var parts = dateStr.split("-").map(Number);
  var y=parts[0], m=parts[1], d=parts[2];
  var hh=0, mm=0;
  if (timeStr && timeStr !== "TBA") {
    var t = timeStr.match(/(\d+):(\d+)\s*(AM|PM)?/i);
    if (t) {
      hh = parseInt(t[1]); mm = parseInt(t[2]);
      if (t[3] && t[3].toUpperCase()==="PM" && hh<12) hh+=12;
      if (t[3] && t[3].toUpperCase()==="AM" && hh===12) hh=0;
    }
  } else if (end) { hh=23; mm=59; }
  return String(y).padStart(4,"0")+String(m).padStart(2,"0")+String(d).padStart(2,"0")+"T"+String(hh).padStart(2,"0")+String(mm).padStart(2,"0")+"00";
}

function _openGoogleCal(id) {
  var e = _CAL_REGISTRY[id];
  if (!e) return;
  var dtStart = _fmtGCalDate(e.date, e.time, false);
  var dtEnd   = _fmtGCalDate(e.dateEnd||e.date, e.timeEnd||e.time, true);
  if (!dtStart) return;
  var p = new URLSearchParams({
    action:   "TEMPLATE",
    text:     e.title||"",
    dates:    dtStart+"/"+dtEnd,
    details:  (e.description||"")+(e.link?"\n\n"+e.link:""),
    location: e.location||"",
  });
  window.open("https://calendar.google.com/calendar/render?"+p.toString(), "_blank");
}

