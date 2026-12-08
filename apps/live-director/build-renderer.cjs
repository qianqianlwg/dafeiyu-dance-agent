const path = require('node:path');
const mods = process.argv[2] || path.resolve(__dirname, 'node_modules');
const out = (name) => path.join(__dirname,'web',name);
// Defer MMD initialization until requested; use the same Three.js runtime and scene types.
const esbuild=require(path.join(mods,'esbuild'));
const options={absWorkingDir:__dirname,bundle:true,platform:'browser',target:'es2022',minify:true,legalComments:'eof',nodePaths:[mods]};
esbuild.buildSync({...options,entryPoints:[path.join(__dirname,'renderer/fish.js')],format:'iife',outfile:out('fish.bundle.js')});
esbuild.buildSync({...options,entryPoints:[path.join(__dirname,'renderer/live-stage.js')],format:'esm',splitting:true,outdir:path.join(__dirname,'web'),entryNames:'live-stage.bundle',chunkNames:'live-stage-[hash]'});
esbuild.buildSync({...options,entryPoints:[path.join(__dirname,'renderer/character/mmd-spring-worker.js')],format:'iife',outfile:out('mmd-spring-worker.bundle.js')});
