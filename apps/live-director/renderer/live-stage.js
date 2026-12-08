import {loadFish} from './live-fish.js';
import {unpack} from './replay.js';
import {createLiveStage} from './stage.js';

async function load(entry,stand){
  const mmd=entry.renderer==='mmd';
  const rig=mmd?await (await import('./character/mmd.js')).loadMmd(entry.asset):await loadFish(entry.asset,{packed:entry.renderer==='deck'});
  if(mmd){
    rig.idle=()=>rig.poseAt(stand,0);
    const ready=rig.canRender;rig.canRender=(take=stand)=>ready(take);
  }
  return rig;
}
window.LiveStage={load,unpack,create:createLiveStage};
