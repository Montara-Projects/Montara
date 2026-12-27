// Ordinary cameras: choose an area in the source frame. No rendering while adjusting.
function flatCameraPixelRisk(source,zoom){
  if(!Number.isFinite(source?.width)||!Number.isFinite(source?.height))
    return zoom>=2?{estimated:false}:null;
  const scale=zoom*(source.movement?1.14:1);
  const width=Math.round(source.width/scale),height=Math.round(source.height/scale);
  const compressed=Number.isFinite(source.mbps)&&source.mbps<18;
  return zoom>1.05&&(width<1200||height<700||(compressed&&zoom>=1.2))
    ? {estimated:true,width,height}:null;
}
function mountFlatCamera(host,initial={},options={}){
  host.classList.add('flat-camera');host.innerHTML='<div class="flat-frame"><img alt="Camera frame: click or drag to choose the visible area" draggable="false"><i class="flat-crop"></i><span class="flat-loading">Loading camera frame…</span></div><p class="flat-quality-warning" role="status" hidden></p><div class="flat-zoom-row"><button type="button" class="btn ghost small flat-out" aria-label="Open the shot">−</button><label>Zoom <output></output><input type="range" min="1" max="6" step=".05" aria-label="Close or open the shot"></label><button type="button" class="btn ghost small flat-in" aria-label="Close the shot">+</button></div><div class="flat-pan"><label>Horizontal<input data-axis="x" type="range" min="0" max="1" step=".005" aria-label="Horizontal framing"></label><label>Vertical<input data-axis="y" type="range" min="0" max="1" step=".005" aria-label="Vertical framing"></label></div><p class="hint">Click to centre the shot. Drag the frame to move it. The area inside the box is kept.</p><button type="button" class="link flat-reset">Original framing</button>';
  const live=options.aspect?document.createElement('canvas'):null;if(live){live.width=180;live.height=320;live.className='flat-live-preview';host.append(live);}
  const image=host.querySelector('img'),frame=host.querySelector('.flat-frame'),box=host.querySelector('.flat-crop'),slider=host.querySelector('input'),loading=host.querySelector('.flat-loading'),warning=host.querySelector('.flat-quality-warning');let value={zoom:1,x:.5,y:.5,...initial},sourceQuality=null;
  const draw=()=>{
    const side=100/value.zoom;
    const sourceAspect=image.naturalWidth/image.naturalHeight || 16/9;
    const w=options.aspect&&!options.contain?side*Math.min(1,options.aspect/sourceAspect):side;
    const h=options.aspect&&!options.contain?side*Math.min(1,sourceAspect/options.aspect):side;
    const cx=Math.max(w/2,Math.min(100-w/2,value.x*100)),cy=Math.max(h/2,Math.min(100-h/2,value.y*100));
    Object.assign(box.style,{left:(cx-w/2)+'%',top:(cy-h/2)+'%',width:w+'%',height:h+'%'});
    if(live && image.naturalWidth){
      const ctx=live.getContext('2d');ctx.fillStyle='#0b0b0d';ctx.fillRect(0,0,live.width,live.height);
      const sx=(cx-w/2)/100*image.naturalWidth,sy=(cy-h/2)/100*image.naturalHeight,sw=w/100*image.naturalWidth,sh=h/100*image.naturalHeight;
      if(options.contain){const scale=Math.min(live.width/sw,live.height/sh),dw=sw*scale,dh=sh*scale;ctx.drawImage(image,sx,sy,sw,sh,(live.width-dw)/2,(live.height-dh)/2,dw,dh);}
      else ctx.drawImage(image,sx,sy,sw,sh,0,0,live.width,live.height);
    }
    for(const axis of ['x','y'])host.querySelector('[data-axis="'+axis+'"]').value=value[axis];
    slider.value=value.zoom;host.querySelector('output').textContent=value.zoom.toFixed(2)+'×';
    if(options.qualityWarning&&warning){
      const risk=flatCameraPixelRisk(sourceQuality,value.zoom);
      warning.hidden=!risk;box.classList.toggle('quality-risk',!!risk);
      warning.textContent=risk?risk.estimated
        ? `Pixelation risk: this crop uses about ${risk.width}×${risk.height} pixels from the original. Low light can make it softer. You can still use this zoom.`
        : 'This close zoom may look pixelated in the final video. Original camera details are unavailable here. You can still use this zoom.'
        : '';
    }
  };

  for(const axis of ['x','y'])host.querySelector('[data-axis="'+axis+'"]').oninput=event=>{value[axis]=Number(event.target.value);draw();};
  const zoom=amount=>{value.zoom=Math.round(Math.max(1,Math.min(6,value.zoom+amount))*100)/100;draw();};
  host.querySelector('.flat-out').onclick=()=>zoom(-.1);host.querySelector('.flat-in').onclick=()=>zoom(.1);slider.oninput=()=>{value.zoom=Number(slider.value);draw();};host.querySelector('.flat-reset').onclick=()=>{value={zoom:1,x:.5,y:.5};draw();};
  frame.onpointerdown=event=>{if(event.button!==0||!image.naturalWidth)return;event.preventDefault();frame.setPointerCapture(event.pointerId);const rect=frame.getBoundingClientRect();if(event.target!==box){value.x=Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width));value.y=Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height));draw();}const start={px:event.clientX,py:event.clientY,...value};frame.onpointermove=move=>{value.x=Math.max(0,Math.min(1,start.x+(move.clientX-start.px)/rect.width));value.y=Math.max(0,Math.min(1,start.y+(move.clientY-start.py)/rect.height));draw();};frame.onpointerup=frame.onpointercancel=()=>{frame.onpointermove=null;frame.onpointerup=null;frame.onpointercancel=null;};};
  if(options.compactControls){
    frame.tabIndex=0;frame.setAttribute('aria-label','Camera framing: drag or use arrow keys to move, plus or minus to zoom');
    frame.onkeydown=event=>{
      const directions={ArrowLeft:['x',-.02],ArrowRight:['x',.02],ArrowUp:['y',-.02],ArrowDown:['y',.02]};
      if(directions[event.key]){event.preventDefault();const [axis,amount]=directions[event.key];value[axis]=Math.max(0,Math.min(1,value[axis]+amount));draw();}
      else if(['+','=','-'].includes(event.key)){event.preventDefault();zoom(event.key==='-'?-.1:.1);}
    };
  }
  image.onload=()=>{loading.hidden=true;draw();};image.onerror=()=>{loading.hidden=false;loading.textContent='Could not load this frame. You can still adjust the zoom.';};draw();
  return {destroy:()=>{image.onload=image.onerror=null;image.removeAttribute('src');},get:()=>({...value}),set:next=>{value={zoom:1,x:.5,y:.5,...next};draw();},setImage:(url,kind)=>{loading.hidden=false;loading.textContent=kind==='photo'?'Loading photo…':'Loading camera frame…';image.alt=kind==='photo'?'Photo: click or drag to choose the visible area':'Camera frame: click or drag to choose the visible area';image.src=url;},setSourceQuality:next=>{sourceQuality=next;draw();}};
}
