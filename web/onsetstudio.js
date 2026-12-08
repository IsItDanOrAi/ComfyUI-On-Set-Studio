// On-Set Studio frontend: adds an "Open On-Set UI" button to the node.
// The editor runs in its own browser tab, served by this node pack at
// /on-set-studio/app/. Its "Send to ComfyUI" button feeds the On-Set Studio
// node. That URL is part of the naming contract documented in nodes.py -- it
// must match the routes there and the vite --base the editor was built with.
//
// onsetstudio-js-v3 (2026-11-27): comments only.
//
// onsetstudio-js-v2 (nodes-v13, 2026-10-22): a SEND REPORT on the node.
// A read-only box shows what the node holds: still or clip, frames, fps,
// seconds, size, and what rides each of out_1..out_4. It fills in when the
// node runs, and the "Check last send" button reads it straight away without
// running the graph (the node may be cached and not run at all).
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { ComfyWidgets } from "../../scripts/widgets.js";

const JS_VERSION = "onsetstudio-js-v3";
console.log(`[On-Set Studio] ${JS_VERSION} loaded`);

function sessionOf(node) {
    const w = (node.widgets || []).find((x) => x.name === "session");
    return (w && w.value) || "default";
}

async function fetchReport(node) {
    try {
        const r = await api.fetchApi(
            "/on-set-studio/send_report?session=" +
                encodeURIComponent(sessionOf(node))
        );
        const j = await r.json();
        return j.text || "(empty)";
    } catch (e) {
        return "could not reach On-Set Studio: " + e;
    }
}

function showReport(node, text) {
    const w = node._onsetReport;
    if (!w) return;
    w.value = text;
    if (w.inputEl) w.inputEl.value = text;
    node.setDirtyCanvas(true, true);
}

app.registerExtension({
    name: "OnSetStudio.OpenEditor",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        // The button attaches by class name, so this string MUST track the
        // node's key in NODE_CLASS_MAPPINGS (nodes.py). A mismatch fails
        // silently -- no error, the button simply never appears.
        if (nodeData.name !== "OnSetStudioNode") return;
        const onCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const r = onCreated ? onCreated.apply(this, arguments) : undefined;
            this.addWidget("button", "Open On-Set UI", null, () => {
                window.open("/on-set-studio/app/", "_blank");
            });
            this.addWidget("button", "Check last send", null, async () => {
                showReport(this, "reading...");
                showReport(this, await fetchReport(this));
            });
            const w = ComfyWidgets["STRING"](
                this,
                "last_send",
                ["STRING", { multiline: true }],
                app
            ).widget;
            w.value = "Press 'Check last send', or run the node.";
            if (w.inputEl) {
                w.inputEl.readOnly = true;
                w.inputEl.style.fontFamily = "monospace";
                w.inputEl.style.fontSize = "11px";
                w.inputEl.style.opacity = "0.9";
            }
            // a readout, not a setting: keep it out of the saved workflow's
            // values so it can never be mistaken for an input
            w.serialize = false;
            w.options = w.options || {};
            w.options.serialize = false; // and out of the prompt sent to the server
            this._onsetReport = w;
            this.setSize([
                Math.max(this.size[0], 380),
                Math.max(this.size[1], 300),
            ]);
            return r;
        };
        const onExecuted = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            if (onExecuted) onExecuted.apply(this, arguments);
            const t = message && message.onset_report;
            if (t && t.length) showReport(this, t[0]);
        };
    },
});
