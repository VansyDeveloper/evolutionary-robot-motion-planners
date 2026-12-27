"""Produce a shared bank of executable source programs with a frozen local LLM."""
import argparse
import hashlib
import json
import time
from pathlib import Path

TASKS = {
    "peg": "Insert the orange end of a horizontal peg into a horizontal socket. Stop while supporting the inserted peg. The free-space gate lies just outside the opening and the end lies inside. Avoid hitting the socket wall.",
    "tool": "Use a long L hook to pull a distant blue cube towards the robot base. The gate positions the low hook beyond the cube, the end sweeps back towards the base. Do not touch the cube with the fingers. Keep hold of the hook.",
    "poke": "Use the blue rod to push the red cube forward into the red and white target. Keep the rod in the fingers, stop with the robot still. Do not touch the cube directly. The gate places the tip behind the cube and stroke pushes toward the circle. Time is short.",
    "stack": "Stack the red block onto the green block, release and withdraw. The gate is a little above the final resting pose. The end is the resting pose.",
    "pyramid": "Build a pyramid. An external goal queue requests one block placement at a time. Write a reusable pick and place routine. The gate is slightly above the final pose. The end is the resting pose. Release and withdraw."
}
WORDS = {"pick":"ASC", "lift":"A", "transfer":"H", "approach":"P", "stroke":"F",
         "withdraw":"R", "wait":"W", "drop":"O"}
HEADER = """Plan a tabletop manipulation with a parallel-jaw robot. Start empty-handed.
Write a short sequence using only these instructions:
- pick: approach source from above, descend to grip pose, and close fingers
- lift: move to a safe height above the source
- transfer: travel at height above the destination
- approach: move to the starting gate of the contact stroke
- stroke: move to the end of the contact stroke
- withdraw: raise the gripper at the destination
- wait: dwell
- drop: open fingers
Use each motion at most once to conserve time. Vertical clearance prevents collisions. Include the contact stroke. Do not return to the start.
Task: """
GRAMMAR = """root ::= action action action action action? action? action? action? "bias " mm " " mm
action ::= ("""+" | ".join('"'+w+'"' for w in WORDS)+""") " "
mm ::= "-"? [0-9]
"""

TASKS = {k:TASKS[k] for k in ("peg","tool","poke")}
SCAFFOLD = """root ::= "pick " "lift "? "transfer "? "approach " "wait "? "stroke " "wait "? "bias " mm " " mm
mm ::= "-"? [0-9]
"""
SHA = "509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c"


def prompt_for(task):
    return ("<|im_start|>system\nYou are a robotics programmer.<|im_end|>\n"
            "<|im_start|>user\n"+HEADER+TASKS[task]+" End with bias followed by lateral and vertical corrections in mm, each -9 to 9. Use 0 for nominal."+"<|im_end|>\n<|im_start|>assistant\n")


def main():
    from llama_cpp import Llama, LlamaGrammar
    a = argparse.ArgumentParser()
    a.add_argument("model")
    a.add_argument("--out", default="bank")
    a.add_argument("--threads", type=int, default=2)
    a.add_argument("--count", type=int, default=192)
    args = a.parse_args()
    root = Path(args.out)
    root.mkdir(exist_ok=True)
    with open(args.model, "rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    assert sha==SHA
    llm = Llama(model_path=args.model, n_ctx=1024, n_threads=args.threads,
                n_threads_batch=args.threads, n_gpu_layers=0, verbose=False)
    for start in range(0,args.count,32):
      for j,task in enumerate(TASKS):
        for i in range(start,min(start+32,args.count)):
            path = root / f"{task}-{i:03}.json"
            if path.exists():
                continue
            seed = 10000000 + i*10+j
            prompt = prompt_for(task)
            t = time.perf_counter()
            result = llm(prompt, max_tokens=96, temperature=0.25 if i%8==0 else .87,
                         top_p=.95, repeat_penalty=1.15, seed=seed,
                         grammar=LlamaGrammar.from_string(SCAFFOLD if i%8==0 else GRAMMAR, verbose=False))
            text = result["choices"][0]["text"].strip()
            *names,tag,y,z = text.split()
            program = "".join(WORDS[w] for w in names)
            assert tag=='bias' and len(program)<=14
            entry = dict(task=task, scaffold=i%8==0, seed=seed, model_sha256=sha, prompt=prompt,
                         text=text, ops=program, y=int(y), z=int(z),
                         seconds=time.perf_counter()-t, usage=result["usage"])
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(entry,indent=2)+"\n")
            tmp.replace(path)
            print(path, text, round(entry["seconds"],1), flush=True)


if __name__ == "__main__":
    main()
