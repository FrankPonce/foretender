"""Background disk saver: rewrite finished parquet files with zstd and trimmed descriptions."""
import glob, os, sys, time
import pandas as pd
D = os.path.join(os.path.dirname(__file__), "..", "data", "ted", "xml")
done_list = os.path.join(D, ".compacted")
done = set(open(done_list).read().split()) if os.path.exists(done_list) else set()
idle = 0
while idle < 90:  # stop after ~30 min without new files
    new = False
    for f in sorted(glob.glob(os.path.join(D, "*.parquet"))):
        b = os.path.basename(f)
        if b in done or time.time() - os.path.getmtime(f) < 30:
            continue
        try:
            d = pd.read_parquet(f)
            if "description" in d:
                d["description"] = d.description.str[:600]
            d.to_parquet(f + ".c", compression="zstd", index=False)
            os.replace(f + ".c", f)
            done.add(b); new = True
            open(done_list, "a").write(b + "\n")
        except Exception as e:
            print("compact fail", b, e, flush=True)
    idle = 0 if new else idle + 1
    time.sleep(20)
