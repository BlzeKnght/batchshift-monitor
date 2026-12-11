"use strict";

const dialog = document.querySelector("#composer");
const form = document.querySelector("#compare");
const demo = document.querySelector("#demo");

function showError(element, error) {
  element.textContent = error.message;
  element.hidden = false;
}

async function submitReport(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.error || "Comparison failed (HTTP " + response.status + ").");
  }
  const report = await response.json();
  window.location.assign("/reports/" + encodeURIComponent(report.id));
}

async function readCSV(file) {
  if (file.size > 1048576) throw new Error("Each CSV must fit within 1 MiB.");
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
  } catch {
    throw new Error("The selected CSV could not be read as UTF-8.");
  }
}

document.querySelector("#open").addEventListener("click", () => dialog.showModal());
document.querySelector("#close").addEventListener("click", () => dialog.close());

demo.addEventListener("click", async () => {
  demo.disabled = true;
  try {
    await submitReport("/api/demo", {});
  } catch (error) {
    showError(document.querySelector("#message"), error);
    demo.disabled = false;
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = form.querySelector("[type=submit]");
  const feedback = document.querySelector("#form-error");
  feedback.hidden = true;
  submit.disabled = true;
  try {
    const data = new FormData(form);
    const reference = await readCSV(data.get("reference"));
    const current = await readCSV(data.get("current"));
    await submitReport("/api/reports", {
      title: data.get("title"), threshold: Number(data.get("threshold")),
      reference, current,
    });
  } catch (error) {
    showError(feedback, error);
    submit.disabled = false;
  }
});
