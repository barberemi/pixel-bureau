// ---------- décor en tuiles LPC Revised (sprites/decor/, CC-BY 3.0 / OGA-BY 3.0, crédits dans CREDITS.md) ----------
// Sols, murs, meubles, sapin : des morceaux de feuilles de 32 px posés sur la grille, comme nos personnages.
// Les feuilles arrivent en data URI (DECOR, 00-config.js) ; une fois chargées, fonds et meubles cuits sont refaits.
const DIMG={};
// un morceau (sx, sy, sw, sh) de la feuille k posé en (dx, dy), au pixel près ; rien tant que la feuille n'est pas chargée
const tuile=(c,k,sx,sy,sw,sh,dx,dy)=>{const im=DIMG[k];if(im&&im.complete&&im.naturalWidth)c.drawImage(im,sx,sy,sw,sh,Math.round(dx),Math.round(dy),sw,sh);};
const RECOLOR={};
// tuile 32 × 32 recolorée vers hex, texture gardée (luminance relative, adoucie par soft) ; mise en cache
function recolor(k,sx,sy,hex,soft){
  const key=k+sx+','+sy+hex+(soft??''); if(RECOLOR[key])return RECOLOR[key];
  const cv=document.createElement('canvas');cv.width=cv.height=32;const im=DIMG[k];
  if(!im||!im.complete||!im.naturalWidth)return cv; // pas encore chargée : case vide, pas mise en cache
  const c=cv.getContext('2d',{willReadFrequently:true});c.drawImage(im,sx,sy,32,32,0,0,32,32);
  const d=c.getImageData(0,0,32,32), p=d.data, n=parseInt(hex.slice(1),16), t=[n>>16,(n>>8)&255,n&255];
  let m=0,cnt=0;for(let i=0;i<p.length;i+=4)if(p[i+3]>0){m+=p[i]*.3+p[i+1]*.59+p[i+2]*.11;cnt++;}m/=Math.max(1,cnt);
  for(let i=0;i<p.length;i+=4){const l=(p[i]*.3+p[i+1]*.59+p[i+2]*.11)/m, f=1+(l-1)*(soft??.7);for(let j=0;j<3;j++)p[i+j]=Math.max(0,Math.min(255,t[j]*f));}
  c.putImageData(d,0,0);return RECOLOR[key]=cv;
}
// tapis en 9 morceaux de 32 px (bloc de 96 × 96 en (bx, by) dans la feuille rug), de w × h, recoloré vers hex
function rug(c,bx,by,x0,y0,w,h,hex){
  const cols=w/32, rows=h/32;
  for(let j=0;j<rows;j++)for(let i=0;i<cols;i++){
    const sx=bx+(i===0?0:i===cols-1?64:32), sy=by+(j===0?0:j===rows-1?64:32);
    if(hex)c.drawImage(recolor('rug',sx,sy,hex,.9),x0+i*32,y0+j*32);else tuile(c,'rug',sx,sy,32,32,x0+i*32,y0+j*32);
  }
}
// le gros fauteuil de direction du boss (RDC, étages, caserne) : dossier aux coins arrondis, capitons, accoudoirs ombrés
function bossChair(c,px,py){px=Math.round(px);py=Math.round(py);
  R(c,px-20,py+30,40,4,'rgba(20,8,4,.3)');
  R(c,px-17,py-2,34,32,'#3e1c1c');R(c,px-18,py,36,28,'#5b2f2f');R(c,px-16,py-3,32,3,'#5b2f2f');
  R(c,px-16,py-1,32,3,'#7a3d3d');R(c,px-16,py+2,2,24,'#6e3636');R(c,px+14,py+2,2,24,'#472222');
  for(const [dx,dy] of [[-9,7],[0,7],[9,7],[-4,15],[5,15]]){R(c,px+dx-1,py+dy,2,2,'#3a1818');R(c,px+dx-1,py+dy-1,2,1,'#7a3d3d');}
  for(const sx of [-1,1]){const ax=sx<0?px-23:px+16;R(c,ax,py+12,7,19,'#3e1c1c');R(c,ax,py+12,7,3,'#7a3d3d');R(c,ax+1,py+15,5,14,'#4f2626');}
}
// feuilles chargées : le fond du RDC, les meubles (recuits) et les fonds des étages sont refaits (ils ont été cuits sans elles)
if(Object.keys(DECOR).length)Promise.all(Object.entries(DECOR).map(([k,src])=>new Promise(res=>{const im=new Image();im.onload=im.onerror=()=>res();im.src=src;DIMG[k]=im;})))
  .then(()=>{for(const k in RECOLOR)delete RECOLOR[k];buildFurniture();buildBg();bakeFurniture();AT_BG=RD_BG=RT_BG=CS_BG=null;});
