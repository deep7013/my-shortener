const requestForm = document.querySelector("#request");
const changeForm = document.querySelector("#change");
const message = document.querySelector("#message");
const email = document.querySelector("#email");
for (const form of [requestForm, changeForm]) {
  form.onsubmit = async event => {
    event.preventDefault();
    const first = form === requestForm;
    const button = form.querySelector("button");
    button.disabled = true;
    email.readOnly = true;
    message.textContent = first ? "Requesting code…" : "Checking code…";
    try {
      const response = await fetch(first ? "/api/auth/forgot-password" : "/api/auth/reset-password", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({email: email.value, ...Object.fromEntries(new FormData(form))})
      });
      const data = await response.json();
      message.textContent = data.message || data.error;
      if (!response.ok) return;
      form.hidden = true;
      if (first) {
        changeForm.hidden = false;
        message.textContent += " It expires in 10 minutes.";
        changeForm.elements.otp.focus();
      } else {
        form.reset();
        document.querySelector("#done").hidden = false;
      }
    } catch {
      message.textContent = "Connection failed. Please try again.";
    } finally {
      button.disabled = false;
      email.readOnly = requestForm.hidden;
    }
  };
}
