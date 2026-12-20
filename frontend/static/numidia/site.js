const checkout = document.querySelector("#checkout");
if (checkout) {
  const sync = () => {
    const online = checkout.elements.payment_method.value === "ONLINE";
    document.querySelector("#simulation").hidden = !online;
    document.querySelector("#explain").textContent = online
      ? "Simulated BLIK payment. No money will be charged."
      : "The staff will confirm payment at the counter. This is a demo.";
  };
  checkout.addEventListener("change", sync);
  checkout.addEventListener(
    "submit",
    () => (checkout.querySelector("button").disabled = true),
  );
  window.addEventListener("pageshow", () => {
    checkout.querySelector("button").disabled = false;
    sync();
  });
  sync();
}
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-confirm]");
  if (button && !window.confirm(button.dataset.confirm)) event.preventDefault();
});
const tracker = document.querySelector("[data-tracker]");
if (tracker) {
  let refreshing = false;
  setInterval(async () => {
    if (
      document.hidden ||
      refreshing ||
      tracker.contains(document.activeElement)
    )
      return;
    refreshing = true;
    try {
      const response = await fetch(location.href, { cache: "no-store" });
      if (response.redirected) {
        location.reload();
        return;
      }
      if (!response.ok) return;
      const next = new DOMParser()
        .parseFromString(await response.text(), "text/html")
        .querySelector("[data-tracker]");
      if (
        next &&
        next.textContent !== tracker.textContent &&
        !tracker.contains(document.activeElement)
      )
        tracker.replaceChildren(...next.childNodes);
    } catch {
      /* Keep the last known order state while offline. */
    } finally {
      refreshing = false;
    }
  }, 10000);
}
