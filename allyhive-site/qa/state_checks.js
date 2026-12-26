() => {
 const out=[]; const P=s=>(s.match(/[\d.]+/g)||[]).map(Number);
 const lum=c=>{const v=c.slice(0,3).map(x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)});return .2126*v[0]+.7152*v[1]+.0722*v[2]};
 const cr=(a,b)=>{const A=lum(a),B=lum(b);return (Math.max(A,B)+.05)/(Math.min(A,B)+.05)};
 const solid=c=>c.length>=3&&!(c.length===4&&c[3]<.5);
 const bgOf=el=>{for(let e=el;e;e=e.parentElement){const c=P(getComputedStyle(e).backgroundColor);if(solid(c))return c;}return [31,61,43];};
 const name=e=>e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(typeof e.className==='string'&&e.className.trim()?'.'+e.className.trim().split(/\s+/).slice(0,2).join('.'):'');
 const vis=e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>2&&r.height>2&&cs.visibility!=='hidden'&&cs.display!=='none'&&+cs.opacity>0.05};
 const ALLOW='.hero-art,.svc-scene,.ai-tile .anim,svg,img,canvas,.wa-float,.ct-pad,video,.shot,.phone-shot,figure';
 document.querySelectorAll('body *').forEach(e=>{
  if(!vis(e)||e.closest(ALLOW))return;
  const cs=getComputedStyle(e), c=P(cs.backgroundColor);
  if(solid(c)&&lum(c)>0.55&&e.getBoundingClientRect().width>30&&!e.matches('.btn-wa,.btn-wa *,.lf-send,.ask-send,::selection'))out.push('light box on dark page: '+name(e)+' "'+(e.innerText||'').trim().slice(0,30)+'"');
  const own=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim().length>1);
  if(own){const fg=P(cs.color);const bg=bgOf(e);const a=fg[3]===undefined?1:fg[3];const f=[0,1,2].map(i=>fg[i]*a+bg[i]*(1-a));const r=cr(f,bg);const big=parseFloat(cs.fontSize)>=24||(parseFloat(cs.fontSize)>=18.6&&+cs.fontWeight>=700);if(r<(big?3:4.5)&&!e.closest('.sr,.skip,[aria-hidden=true]'))out.push('low contrast text '+r.toFixed(1)+': '+name(e)+' "'+e.textContent.trim().slice(0,30)+'"');}
  if(e.matches('input:not([type=hidden]):not([type=checkbox]):not([type=radio]),select,textarea,.lf-pill,.lf-cc')&&!e.closest('.roi-in,.lf-cc')){const pb=bgOf(e.parentElement),bc=P(cs.borderTopColor),bw=parseFloat(cs.borderTopWidth),own=solid(c)?c:pb;
    if(!((bw>0.5&&cr(bc,pb)>=1.35)||cr(own,pb)>=1.2)) out.push('control has no visible edge: '+name(e));
    const fg=P(cs.color); if(cr(fg,own)<4.5 && !(e.matches('select')&&e.closest('.lf-cc'))) out.push('control text low contrast: '+name(e));}
  if(e.matches('input[type=checkbox],input[type=radio]')){const r=e.getBoundingClientRect();if(+cs.opacity<.1||r.width<6){const lab=e.closest('label');const b=lab&&getComputedStyle(lab,'::before');if(!b||b.content==='none'||b.content==='normal')out.push('tick box not visible: '+name(lab||e));}}
 });
 const t=document.body.innerText; if(/sathish/i.test(t))out.push('personal name "Sathish" shown');
 document.querySelectorAll('a[href^="mailto:"]').forEach(a=>{if(!/info@allyhive\.in/.test(a.href))out.push('email link not info@: '+a.href)});
 return [...new Set(out)].slice(0,40);
}
