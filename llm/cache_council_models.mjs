import {pipeline,env} from '@huggingface/transformers';
if(process.env.MIDAS_MODEL_CACHE)env.cacheDir=process.env.MIDAS_MODEL_CACHE;
for(const model of ['onnx-community/Qwen2.5-0.5B-Instruct','onnx-community/SmolLM2-135M-Instruct-ONNX-MHA']){
 const p=await pipeline('text-generation',model,{dtype:'q4',device:'cpu'});await p.dispose();console.log('Cached '+model);
}
