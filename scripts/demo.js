const byId = id => document.getElementById(id);
byId("shorten-form").onsubmit = event => {
  event.preventDefault();
  const result = byId("result");
  const value = byId("url").value.trim();
  let destination;
  try {
    destination = new URL(value.includes("://") ? value : "https://" + value);
    if (!["http:", "https:"].includes(destination.protocol) || !destination.hostname.includes(".") ||
        destination.username || destination.password || /\s/.test(value)) throw Error();
  } catch {
    result.textContent = "Enter a valid website address.";
    return;
  }
  const alias = byId("vanity").value || Math.random().toString(36).slice(2,10);
  const days = byId("expires").value;
  result.innerHTML = '<b>Sample short link</b><div class="row"><input readonly aria-label="Sample link"><button type="button">Copy sample</button></div><p></p><small></small>';
  const input = result.querySelector("input");
  input.value = "https://short.example/" + alias;
  result.querySelector("p").textContent = "Destination → " + destination.href;
  result.querySelector("small").textContent = days ? "Expires in " + days + " day(s)" : "No expiry";
  const button = result.querySelector("button");
  button.onclick = async () => {
    try { await navigator.clipboard.writeText(input.value); button.textContent = "Copied!"; }
    catch { input.select(); button.textContent = "Copy manually"; }
  };
};
