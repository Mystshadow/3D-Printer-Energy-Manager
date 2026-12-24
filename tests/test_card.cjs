/* Lightweight tests of card output and configuration without HA / a browser. */
const assert = require("node:assert/strict");
global.HTMLElement = class { attachShadow(){this.shadowRoot={querySelector:()=>null}} };
const defs = new Map();
global.customElements = { get:k=>defs.get(k), define:(k,v)=>defs.set(k,v) };
global.window = {};
require("../custom_components/printer_energy_manager/www/card.js");
const C = defs.get("printer-energy-card");
const c = new C();
c._config = {mode:"overview",entity:"all"};
c._hass = {language:"de",states:{}};
const b={kwh:3.647,cost:.926338,print:3.5,standby:.147,unknown:0,print_cost:.889,standby_cost:.037338,unknown_cost:0,jobs:1,job_kwh:3.647,job_cost:.926338};
const p={id:"sensor.test",printer_name:"H2C <test>",currency:"EUR",price:.254,status:"finish",category:"standby",meter_available:true,power:18,source_meter:25,started:"2026-12-13T10:00:00+01:00",job:null,last:{kwh:3.647,cost:.926338,watts:183,seconds:71760},periods:Object.fromEntries(["day","week","month","year"].map(k=>[k,{key:"2026",current:b,previous_key:"2025",previous:null}])),lifetime:b,history:[{kwh:3.647,cost:.926338,watts:183,seconds:71760,end:"2026-12-15T20:00:00+01:00"}],daily:[{date:"2026-12-15",kwh:3.647}],monthly:[{date:"2026-12",kwh:3.647}],discarded_jobs:0};
for (const mode of ["overview","periods","charts","history","details","all"]) {
 const html=c.contents(mode,[p]);
 assert.ok(html.includes("3,647")||html.includes("3,500"),mode);
 assert.ok(!html.includes("<test>"),"unsafe HTML");
 assert.ok(!html.includes("NaN"),mode);
}
assert.ok(c.overview([p]).includes("Noch")===false);
assert.ok(c.overview([{...p,job:{valid:false,kwh:0,cost:0}}]).includes("unvollständig"));
assert.ok(c.periods([p,{...p,printer_name:"X1C",id:"sensor.other"}]).includes("7,294"));
assert.ok(c.overview([{...p,last:null}]).includes("Noch kein Druck"));
console.log("Card markup checks passed (6 modes, escaping, missing values, totals).");
c._config.decimals="2";
assert.ok(c.contents("overview",[p]).includes("3,65 kWh"));
assert.ok(c.contents("overview",[p]).includes("0,254 €/kWh"));
assert.ok(c.contents("overview",[p]).includes("Fertig"));
c._config.decimals="";
assert.ok(c.contents("overview",[{...p,precision:2}]).includes("3,65 kWh"));
assert.ok(c.contents("overview",[{...p,precision:3}]).includes("3,647 kWh"));
assert.ok(c.periodDate("2026-12-14","week").includes("KW 51 / 2026"));
assert.ok(c.periodDate("2024-12-30","week").includes("KW 1 / 2025"));
assert.ok(c.periodDate("2026-12","month").includes("Dezember 2026"));
assert.ok(c.contents("overview",[p,{...p,printer_name:"X1C",id:"sensor.other"}]).includes("7,294 kWh"));
assert.ok(c.contents("details",[p]).includes("splitbar"));
const hour=Math.floor(Date.now()/3600000)*3600;
assert.ok(c.powerChart([{...p,power_hours:[{hour,watts:120}]}]).includes("120,0 W"));
assert.ok(c.powerChart([p]).includes("Noch keine Leistungsdaten"));
assert.ok(c.csv([{...p,printer_name:"=HYPERLINK(1)"}]).includes("'=HYPERLINK(1)"));
assert.ok(c.csv([p]).includes("3.647"));
console.log("v0.1.1: precision, euro, price, ISO week, aggregate, chart and CSV checks passed.");
const updated={...p,category:"print",status:"running",job:{name:"<svg onload=alert(1)>",valid:true,kwh:.15,cost:.0381,seconds:3600,watts:150,cost_hour:.0381,remaining_seconds:3600,predicted_kwh:.3,predicted_cost:.0762},lifetime:{...b,print_seconds:3600,standby_seconds:7200,unknown_seconds:0,standby_watts:15,print_cost_hour:.0381}};
const live=c.contents("overview",[updated]);
assert.ok(live.includes("Geschätzte Gesamtkosten"));
assert.ok(live.includes("0,076 €"));
assert.ok(live.includes("150,0 W"));
assert.ok(!live.includes("<svg onload="));
assert.ok(!c.contents("overview",[{...updated,job:{...updated.job,valid:false}}]).includes("Geschätzte Gesamtkosten"));
assert.ok(c.contents("compare",[updated]).includes("Ø gemessene Standby-Leistung"));
assert.ok(c.contents("details",[updated]).includes("2 h 0 min"));
assert.equal(c.change(2,1),"+100,0 %");
assert.equal(c.change(1,0),"—");
assert.equal(c.change(0,1),"-100,0 %");
assert.ok(c.contents("periods",[updated]).includes("kein Vergleich gleich langer Abschnitte"));
assert.ok(c.csv([{...updated,history:[{...updated.job,name:"=malicious"}]}]).includes("'=malicious"));
console.log("v0.1.2: live forecast, invalid job, comparison, operating times, percentage, metadata and CSV escape passed.");
const partial={...p,other_history:[{outcome:"incomplete",kwh:.1,cost:.0254,seconds:60,name:"Partial",end:"2026-12-16T20:00:00+01:00"}]};
assert.ok(c.contents("history",[partial]).includes("Unvollständig"));
assert.ok(c.contents("history",[partial]).includes("Erfasster Teilverbrauch"));
assert.ok(!c.csv([partial]).includes("Partial"));
for(const [lang,expected] of [["fr","Impression en cours"],["es","Impresión actual"],["it","Stampa in corso"],["nl","Huidige print"],["pl","Bieżący wydruk"],["ja","Current print"]]){
  c._hass.language=lang;
  const html=c.contents("overview",[updated]);
  assert.ok(html.includes(expected),lang);
  assert.ok(!html.includes("NaN"),lang);
}
console.log("v0.1.5: partial history, CSV exclusion and language fallback checks passed.");
c._hass.language="de";
const times={...updated,lifetime:{...updated.lifetime,operating_seconds:10800,observed_seconds:12600,off_seconds:1800}};
const detail=c.contents("details",[times]);
assert.ok(detail.includes("Gesamte Betriebszeit"));
assert.ok(detail.includes("3 h 0 min"));
assert.ok(detail.includes("Gesamte erfasste Zeit"));
assert.ok(detail.includes("3 h 30 min"));
assert.ok(c.contents("compare",[times]).includes("Gesamte Betriebszeit"));
c._hass.language="fr";
assert.ok(c.contents("details",[times]).includes("Temps total de fonctionnement"));
console.log("v0.1.6: operating/observed time, comparison and translation checks passed.");
c._hass.language="de";
const cleanDetails=c.contents("details",[times]);
assert.ok(cleanDetails.includes("Anteile am Energieverbrauch"));
assert.ok(!cleanDetails.includes("0.1."));
assert.ok(!cleanDetails.includes("<h3>H2C"));
assert.ok(c.contents("details",[times,{...times,printer_name:"X1C",id:"sensor.other"}]).includes("<h3>X1C</h3>"));
assert.ok(!c.contents("compare",[times]).includes("0.1."));
console.log("v0.1.7: energy-share label, no legacy version notices, single/multi-printer detail headers.");
// RC3: optional title image only for the current active print.
c._hass.language="de";
const cover="image.cover", stamp="2026-01-03T10:00:15+00:00";
const coverJob={...updated, image_entity:cover,job:{...updated.job,start:"2026-01-03T10:00:00+00:00"}};
const coverState={state:stamp,attributes:{entity_picture:"/api/image_proxy/image.cover?token=demo"}};
c._hass.states[cover]=coverState;
assert.ok(c.currentPrint(coverJob).includes('class="print-preview"'));
assert.ok(c.currentPrint(coverJob).includes("Druckvorschau vergrößern"));
// HA can assign a non-function property named "preview" after initial render.
// This must never shadow the integration's private preview renderer.
for (const hostPreview of [false,true,undefined]) {
 c.preview=hostPreview;
 assert.ok(c.currentPrint(coverJob).includes('class="print-preview"'));
 assert.ok(c.contents("overview",[coverJob]).includes("Druckvorschau vergrößern"));
}
delete c.preview;
console.log("RC3: host preview property cannot shadow the card renderer.");

assert.ok(c.currentPrint({...coverJob,job:{...coverJob.job,valid:false}}).includes('class="print-preview"'));
for(const category of ["standby","off","unknown"]){
 assert.ok(!c.currentPrint({...coverJob,category}).includes('class="print-preview"'),category);
}
assert.ok(!c.currentPrint({...coverJob,job:null}).includes('class="print-preview"'));
assert.ok(!c.currentPrint({...coverJob,image_entity:""}).includes('class="print-preview"'));
assert.ok(!c.contents("history",[coverJob]).includes('class="print-preview"'));
for(const state of ["unavailable","unknown","2026-01-03T09:59:59+00:00"]){
 c._hass.states[cover]={...coverState,state};
 assert.equal(c.imageUrl(coverJob),"",state);
}
for(const entity_picture of ["https://evil.example/x","//evil.example/x","javascript:alert(1)","/api/image_proxy/image.other?token=demo","/api/image_proxy/../other","/api/image_proxy/image.cover#hash"]){
 c._hass.states[cover]={...coverState,attributes:{entity_picture}};
 assert.equal(c.imageUrl(coverJob),"",entity_picture);
}
c._hass.states[cover]=coverState;
assert.ok(c.imageUrl(coverJob).includes("pem_ts="));
assert.ok(c.currentPrint({...coverJob,category:"unknown",status_gap_pending:true}).includes("derselbe Druck wird überprüft"));
assert.ok(!c.currentPrint({...coverJob,category:"unknown",status_gap_pending:true}).includes("Messung unvollständig"));
const fakeBody={innerHTML:""},fakeTitle={textContent:""},fakeDialog={
 open:false,querySelector:s=>s===".dialog-body"?fakeBody:fakeTitle,
 showModal(){this.open=true},close(){this.open=false}
};
c.shadowRoot.querySelector=s=>s==="dialog"?fakeDialog:null;
c.items=()=>[coverJob];
c.open("image",coverJob.id);
assert.ok(fakeDialog.open);
assert.ok(fakeBody.innerHTML.includes('class="full-preview"'));
c.items=()=>[{...coverJob,category:"standby",job:null}];
c.refreshDialog();
assert.equal(fakeDialog.open,false);
assert.equal(fakeBody.innerHTML,"");
c.items=()=>[coverJob];
c.open("image",coverJob.id);
c.items=()=>[{...coverJob,job:{...coverJob.job,start:"2026-01-03T10:00:10+00:00"}}];
c.refreshDialog();
assert.equal(fakeDialog.open,false);
console.log("RC3: current preview, stale/unavailable/unsafe images, modal lifecycle and pending connection checked.");
