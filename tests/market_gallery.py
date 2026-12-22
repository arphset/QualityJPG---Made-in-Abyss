"""Build a self-contained, offline index next to the locally held photos."""
import csv
import json
from pathlib import Path

with Path("docs/market.csv").open(encoding="utf-8-sig") as src:
    data = list(csv.DictReader(src, delimiter=";"))
assert len(data) == 150
page = """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QualityJPG · Проверка на объявлениях</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f6f2;color:#132f37;font:16px/1.45 'Segoe UI',sans-serif}
main{width:min(1200px,93%);margin:38px auto}h1{font-size:clamp(28px,4vw,48px);letter-spacing:-.04em;line-height:1.1;margin:10px 0}
p{margin:10px 0 20px;max-width:780px}small,header{font-weight:600;letter-spacing:.045em;color:#24655e}
nav,header,footer{display:flex;align-items:center;gap:12px;flex-wrap:wrap;justify-content:space-between}
details{border:1px solid #c9d6d3;background:white;border-radius:12px;padding:14px 18px}
summary{cursor:pointer;color:#115c54;font-weight:650}details p{max-width:920px;margin-bottom:12px}
#info p{font-size:15px;margin-top:12px;padding:10px;background:#edf6f1;border-radius:8px}
nav{padding:14px 0;border-block:1px solid #c9d6d3;margin:20px auto;color:#375458}
button,select,input{font:inherit;color:inherit;background:white;cursor:pointer;border:1px solid #c1d0cc;border-radius:8px;padding:8px 11px}
input{width:7em}button:hover,select:hover{border-color:#177368}button:focus-visible{outline:3px solid #0e7268}
#cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:18px}
.card{display:block;text-align:left;padding:13px;border-radius:14px}
.card img{height:196px;width:100%;object-fit:contain;background:#eef0ee;border-radius:8px;display:block;margin:10px auto}
.row{display:grid;grid-template-columns:1fr 1fr 1fr;color:#506569;font-size:13px;gap:5px}
.row b{display:block;color:#193b43;font-size:22px;font-variant-numeric:tabular-nums}.row span:nth-child(2) b{color:#087261}
header{font-size:13px}dialog{border:none;border-radius:18px;max-width:min(900px,96%);color:inherit;padding:22px}
dialog::backdrop{background:#0b222ccb}dialog img{width:100%;height:min(55vh,520px);object-fit:contain;background:#f3f5f3}
#detail{display:grid;grid-template-columns:1.3fr 1fr;gap:22px;margin-top:18px}h2{font-size:18px;margin:18px 0 4px}
#frame{position:relative}#area{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
#toggle{width:auto;accent-color:#087261}#legend{font-size:14px;color:#375458}
#showBox{display:block;font-weight:600;cursor:pointer;margin-top:8px}
ul{padding-left:20px;margin-top:6px}li{margin:4px 0}footer{margin-top:15px}
@media(max-width:680px){#detail{grid-template-columns:1fr}dialog img{height:30vh}.row{font-size:12px}}
</style>
<main><small>QUALITYJPG &nbsp; / &nbsp; KUFAR &nbsp; / &nbsp; 22.12.2026</small>
<h1>Проверка на 150 объявлениях</h1>
<p>Первые 100 фото выбраны случайно. Ещё 50 специально отобраны из-за заметных проблем. Откройте снимок, чтобы сравнить штрафы. Баллы по шкале от 1 до 10. Визуальный ориентир дал ИИ по миниатюрам. Уменьшение снимка площадкой влияет на результат.</p>
<details><summary>Как получился балл и почему система ошибается?</summary>
<p><b>Было</b> — сохранённый результат предыдущей версии на том же файле. <b>Стало</b> — новый анализ. Порог остался 6 из 10. У проблемных фото число пропусков снизилось с 45 до 41. Среди 92 визуально пригодных число отклонений выросло с 1 до 3.</p>
<p><b>Шаг 1.</b> Из 10 вычитаем штрафы за резкость, свет, композицию и качество файла. Для разрешения берём меньшую из долей длинной стороны от 800 и короткой от 600 пикселей, максимум 1. За потерю деталей вычитаем 4 × (1 − доля²).</p>
<p><b>Шаг 2.</b> MUSIQ — готовая нейросеть, которая рассматривает фрагменты снимка в нескольких масштабах и предсказывает впечатление от его качества. Переводим ответ в баллы по формуле 1 + 0,09 × ответ. Берём меньший из двух баллов, чтобы дважды не списывать за одну нерезкость. При ровном белом каталожном фоне этот шаг пропускаем.</p>
<p><b>Шаг 3.</b> Проверяем светлое пятно с ореолом, противоположные чёрные поля и касание рамкой товара нескольких краёв. Эти признаки могут означать блик, потерю полезной площади или обрезку. Например, крупный план тоже может касаться краёв.</p>
<p><b>Ограничение.</b> Модель не знает, какой предмет продают. Резкая фотография с перекрытым товаром может пройти проверку. Визуальный ориентир и причины отбора в расчёте не используются.</p>
<p><b>Как находится товар?</b> Программа сначала ищет однотонный фон. Если это не помогло, она проверяет рамки, которые предложила нейросеть YOLO. Если подходящей рамки нет, применяется GrabCut.</p>
<p><b>GrabCut простыми словами.</b> Представьте фотографию сумки на ковре. Вдоль краёв виден ковёр. Алгоритм принимает краевую полоску за фон, затем сравнивает цвета внутри и снаружи и ищет границу по резким изменениям цвета. Он трижды уточняет, какие точки относятся к переднему плану. Он не знает, что продаётся именно сумка. Если ручка похожа на ковёр, алгоритм может её потерять.</p>
<p><b>Как это влияет на балл?</b> Вокруг выделенных точек строится прямоугольник. Его площадь делится на площадь снимка. При доле меньше 25% возможен штраф за мелкий предмет. Для GrabCut штраф вдвое мягче, потому что граница приблизительна. Раньше результат мог меняться между запусками. Теперь начальное состояние одинаковое. Все 150 оценок повторились в обратном порядке.</p>
</details>
<nav><select id="group" aria-label="Выборка"><option value="">Все объявления</option><option value="miss">Прошли из проблемных</option><option value="caught">Отклонены из проблемных</option><option value="reject">Визуально ≥ 6, итог ниже</option><option value="cross">Стали ниже 6</option><option value="challenge">Проблемные 50</option><option value="random">Случайные 100</option><option value="holdout">Контрольные 40</option><option value="review">Первые 60</option></select>
<select id="order" aria-label="Порядок"><option value="id">По номеру</option><option value="diff">Наибольшее расхождение</option><option value="change">Сильнее всего изменились</option><option value="low">Низкие оценки первыми</option></select>
<input type="search" id="search" placeholder="№ фото" aria-label="Номер фото"><strong id="summary"></strong></nav>
<div id="cards"></div>
<dialog><header><span id="title"></span><button id="close">Закрыть ×</button></header>
<div id="detail"><div><div id="frame"><img id="photo" alt="Фото объявления"><svg id="area" aria-hidden="true"></svg></div>
<label id="showBox"><input id="toggle" type="checkbox"> Показать выделение</label><p id="legend"></p></div><div id="info"></div></div>
<footer><button id="prev">← Назад</button><button id="next">Далее →</button></footer></dialog></main>
<script>
const data=DATASET;
const regions=REGION_DATA;
const $=id=>document.getElementById(id);
const dialog=document.querySelector('dialog');
const fmt=x=>Number(x).toFixed(1).replace('.',',');
const label=r=>'№ '+r.file.slice(0,3)+' · '+(r.group==='challenge'?'Проблемный':r.group==='holdout'?'Контроль':'Разбор');
const size=r=>r.width+' × '+r.height;
const scores=r=>'<div class="row"><span>Было<b>'+fmt(r.before)+'</b></span><span>Стало<b>'+fmt(r.after)+'</b></span><span>Визуально<b>'+fmt(r.visual)+'</b></span></div>';
const diff=r=>Math.abs(r.after-r.visual);
let current=[],index=0;
function render(){
 const g=$('group').value;
 current=data.filter(r=>((g==='miss'&&r.group==='challenge'&&r.after>=6)||(g==='caught'&&r.group==='challenge'&&r.after<6)||(g==='reject'&&r.visual>=6&&r.after<6)||(g==='cross'&&r.before>=6&&r.after<6)||!$('group').value||r.group===$('group').value||($('group').value==='random'&&r.group!=='challenge'))&&r.file.slice(0,3).includes($('search').value.trim()));
 const compare={diff:r=>-diff(r),change:r=>-Math.abs(r.before-r.after),low:r=>+r.after,id:r=>parseInt(r.file)};
 const key=compare[$('order').value];
 current.sort((a,b)=>key(a)-key(b));
 $('summary').textContent=current.length?'Фото '+current.length+' · средний балл '+fmt(current.reduce((s,r)=>s+Number(r.after),0)/current.length):'Нет совпадений';
 $('cards').replaceChildren();
 current.forEach((r,i)=>{
  const card=document.createElement('button');card.className='card';
  card.innerHTML='<header><span>'+label(r)+'</span><span>'+size(r)+'</span></header><img loading="lazy" alt="" src="photos/'+r.file+'">'+scores(r);
  card.onclick=()=>show(i);$('cards').appendChild(card);
 });
}
function show(i){
 index=(i+current.length)%current.length;
 const r=current[index];$('title').textContent=label(r)+' · '+size(r);$('photo').src='photos/'+r.file;
 $('info').innerHTML=scores(r);
 const region=regions[r.file], svg=$('area');
 svg.replaceChildren();
 $('showBox').style.display=region?'block':'none';
 $('legend').textContent=region?'Бирюзовым показана найденная область, жёлтым — рамка вокруг неё. Рамка занимает '+fmt(r.fill_after)+'% кадра.':'Объект не удалось выделить.';
 if(region){
  const [x,y,x2,y2]=region.box;
  svg.setAttribute('viewBox',[0,0,region.width,region.height].join(' '));
  const path=region.outline.map(c=>'M'+c.map(p=>p.join(',')).join('L')+'Z').join(' ');
  svg.innerHTML='<path fill="#00d9bf" fill-opacity="0.32" stroke="#00ffe0" stroke-width="2" d="'+path+'"/><rect x="'+x+'" y="'+y+'" width="'+(x2-x)+'" height="'+(y2-y)+'" stroke="#ffdf41" fill="none" stroke-width="4"/>';
 }
 svg.style.visibility=$('toggle').checked?'visible':'hidden';

 if(r.observation){
  const issue=document.createElement('p');
  issue.textContent='Почему отобрали. '+r.observation;
  $('info').append(issue);
 }
 const method=document.createElement('div');
 method.textContent='Объект: '+({'центральная область':'GrabCut, приблизительная граница','YOLO':'рамка нейросети YOLO','однородный фон':'отличие от фона','не выделен':'граница не найдена'}[r.method]||r.method);
 $('info').append(method);
 const note=document.createElement('p');
 const opinion=r.opinion_limit?'MUSIQ даёт '+fmt(r.opinion_limit)+' из 10.':'Белый фон, MUSIQ пропущена.';
 note.textContent='По правилам '+fmt(r.rule_score)+'. '+opinion+' После сравнения остаётся '+fmt(Math.min(+r.rule_score,Number(r.opinion_limit||10)))+'. Дополнительно снято '+fmt(r.scene_loss)+'. '+(r.after>=6?'Порог пройден.':'Ниже порога.');
 $('info').append(note);
 for(const [name,value] of [['Штрафы до изменения',r.old_penalty],['Итоговые штрафы',r.new_penalty]]){
  const h=document.createElement('h2');h.textContent=name;$('info').append(h);
  const ul=document.createElement('ul');
  for(const reason of (value||'Штрафов нет').split(' | ')){let li=document.createElement('li');li.textContent=reason;ul.append(li)}
  $('info').append(ul);
 }
 if(!dialog.open)dialog.showModal();
}
$('toggle').onchange=()=>{$('area').style.visibility=$('toggle').checked?'visible':'hidden'};
$('prev').onclick=()=>show(index-1);$('next').onclick=()=>show(index+1);$('close').onclick=()=>dialog.close();
dialog.onkeydown=e=>{if(e.key==='ArrowRight')show(index+1);if(e.key==='ArrowLeft')show(index-1)};
for(const id of ['order','group','search'])$(id).oninput=render;
render();
</script></html>"""
region_file = Path("dataset/regions.json")
if region_file.exists():
    region_data = json.loads(region_file.read_text())
    page = page.replace("REGION_DATA", json.dumps(region_data))
else:
    page = page.replace("REGION_DATA", "{}")
Path("dataset/index.html").write_text(page.replace("DATASET", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
