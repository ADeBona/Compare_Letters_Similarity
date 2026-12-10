// Runs the letter_similarity Python package in the browser with Pyodide.
// Messages in:  {id, type: "pair" | "set", ...}
// Messages out: {type: "status", text} | {type: "ready"} | {type: "progress", done, total}
//               {id, type: "result", result} | {id, type: "error", message}

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
const MODULES = ["__init__", "preprocess", "metrics", "plots", "synth", "web"];

importScripts(PYODIDE + "pyodide.js");

let pyodide = null;

async function boot() {
  postMessage({ type: "status", text: "Loading Python" });
  pyodide = await loadPyodide({ indexURL: PYODIDE });
  postMessage({ type: "status", text: "Loading NumPy, SciPy, OpenCV and scikit-image" });
  await pyodide.loadPackage(["numpy", "scipy", "scikit-image", "opencv-python", "matplotlib"]);
  postMessage({ type: "status", text: "Loading the comparison code" });
  pyodide.FS.mkdirTree("/home/pyodide/letter_similarity");
  for (const name of MODULES) {
    const res = await fetch(`letter_similarity/${name}.py`);
    if (!res.ok) throw new Error(`Could not load letter_similarity/${name}.py`);
    pyodide.FS.writeFile(`/home/pyodide/letter_similarity/${name}.py`, await res.text());
  }
  await pyodide.runPythonAsync("import sys; sys.path.insert(0, '/home/pyodide'); import letter_similarity.web");
  postMessage({ type: "ready" });
}

const booted = boot().catch((err) => {
  postMessage({ type: "fatal", message: String(err && err.message ? err.message : err) });
  throw err;
});

function toPy(value) {
  return pyodide.toPy(value);
}

onmessage = async (event) => {
  const msg = event.data;
  try {
    await booted;
    const web = pyodide.pyimport("letter_similarity.web");
    let out;
    if (msg.type === "pair") {
      out = web.compare_pair(
        toPy(msg.a.bytes), msg.a.name, toPy(msg.b.bytes), msg.b.name,
        msg.a.roi ? toPy(msg.a.roi) : null, msg.b.roi ? toPy(msg.b.roi) : null,
        msg.weights ? toPy(msg.weights) : null, msg.align !== false,
      );
    } else if (msg.type === "set") {
      const items = msg.items.map((it) => toPy([it.name, it.bytes]));
      const progress = (done, total) => postMessage({ type: "progress", done, total });
      out = web.compare_set(toPy(items), msg.clusters || null, msg.weights ? toPy(msg.weights) : null, progress);
    } else {
      throw new Error("Unknown request " + msg.type);
    }
    const result = out.toJs({ dict_converter: Object.fromEntries });
    out.destroy();
    web.destroy();
    postMessage({ id: msg.id, type: "result", result });
  } catch (err) {
    let text = String(err && err.message ? err.message : err);
    // Keep the last line of a Python traceback, which names the problem.
    const lines = text.trim().split("\n");
    text = lines[lines.length - 1];
    postMessage({ id: msg.id, type: "error", message: text });
  }
};
