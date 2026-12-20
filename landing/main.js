// Hero demo: crawler stops → red → auto-fix → green, on a loop. Reduced motion: stay green.
const steps = [
  ["g", "1 分鐘前有動靜", "2 個工作＋Claude 指揮", false, 3500],
  ["r", "16 分鐘沒動靜", "1 個停了", true, 1800],
  ["r", "自動重開中…", "1 個停了", true, 1600],
  ["g", "剛剛自動修好・1 分鐘前有動靜", "2 個工作＋Claude 指揮", false, 3500],
];
const dot = document.getElementById("demo-dot"), text = document.getElementById("demo-text"),
  card = document.getElementById("demo-card"), meta = document.getElementById("demo-meta"),
  brand = document.getElementById("brand-dot");
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  let i = 0;
  const tick = () => {
    const [c, t, m, bad, ms] = steps[i];
    dot.className = brand.className = "dot " + c; text.textContent = t; meta.textContent = m; card.classList.toggle("bad", bad);
    i = (i + 1) % steps.length; setTimeout(tick, ms);
  };
  tick();
}

// Copy install lines.
document.getElementById("copy").addEventListener("click", async (e) => {
  try { await navigator.clipboard.writeText(document.getElementById("cmd").textContent.trim()); e.target.textContent = "已複製"; }
  catch { e.target.textContent = "請手動選取"; }
  setTimeout(() => (e.target.textContent = "複製"), 2000);
});

// Fade sections in.
const io = new IntersectionObserver((es) => es.forEach((x) => x.isIntersecting && (x.target.classList.add("in"), io.unobserve(x.target))), { threshold: 0.12 });
document.querySelectorAll("main section:not(.hero)").forEach((s) => { s.classList.add("reveal"); io.observe(s); });
