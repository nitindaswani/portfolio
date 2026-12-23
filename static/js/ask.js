const askForm = document.querySelector("[data-ask-form]");
const log = document.querySelector("#conversation");
const questionInput = askForm.elements.question;
const submit = askForm.querySelector("[type=submit]");
const cancel = askForm.querySelector("[data-cancel]");
const statusLine = askForm.querySelector("[data-chat-status]");
const announcement = askForm.querySelector("[data-chat-announcement]");
const suggestions = askForm.querySelector(".suggestions");
const reset = document.querySelector("[data-reset]");
const turns = [];
let pending;

function scrollToLatest(force = false) {
    if (force || log.scrollHeight - log.scrollTop - log.clientHeight < 95) {
        log.scrollTop = log.scrollHeight;
    }
}

function message(author, text = "") {
    const isVisitor = author === "You";
    const row = document.createElement("div");
    row.className = isVisitor ? "chat-line chat-line-user" : "chat-line";
    row.dataset.turn = "";
    const avatar = document.createElement("span");
    avatar.className = isVisitor ? "chat-avatar chat-avatar-user" : "chat-avatar chat-avatar-bot";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = isVisitor ? "Y" : "N";
    const bubble = document.createElement("div");
    bubble.className = "chat-message";
    const name = document.createElement("strong");
    name.textContent = author;
    const body = document.createElement("p");
    body.textContent = text;
    if (!text) {
        body.className = "chat-typing";
        body.setAttribute("aria-label", "Assistant is typing");
    }
    bubble.append(name, body);
    row.append(avatar, bubble);
    log.append(row);
    const history = log.querySelectorAll("[data-turn]");
    if (history.length > 12) history[0].remove();
    scrollToLatest(true);
    return body;
}

async function readEvents(response, body) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffered = "";
    let answer = "";
    try {
        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffered += decoder.decode(value, { stream: true });
            if (buffered.length > 16000) throw new Error("The reply was too long.");
            const frames = buffered.split("\n\n");
            buffered = frames.pop();
            for (const frame of frames) {
                if (!frame.startsWith("data: ")) continue;
                const event = JSON.parse(frame.slice(6));
                if (event.error) throw new Error(event.error);
                if (event.text) {
                    answer += event.text;
                    if (answer.length > 1800) throw new Error("The reply was too long.");
                    body.removeAttribute("aria-label");
                    body.className = "";
                    body.textContent = answer;
                    scrollToLatest();
                }
                if (event.done && answer.trim()) return answer;
            }
        }
        throw new Error("The reply was interrupted. Please try again.");
    } finally {
        await reader.cancel().catch(() => {});
    }
}

suggestions.hidden = false;
reset.hidden = false;
reset.addEventListener("click", () => {
    log.querySelectorAll("[data-turn], [data-server-message]").forEach((row) => row.remove());
    turns.length = 0;
    questionInput.value = "";
    statusLine.textContent = "";
    announcement.textContent = "";
    suggestions.hidden = false;
    questionInput.focus();
});
suggestions.addEventListener("click", (event) => {
    const question = event.target.closest("[data-question]");
    if (!question) return;
    questionInput.value = question.dataset.question;
    questionInput.focus();
});
cancel.addEventListener("click", () => pending?.abort());

askForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (pending) return;
    const question = questionInput.value.trim();
    if (!question) return;
    statusLine.textContent = "";
    announcement.textContent = "";
    suggestions.hidden = true;
    pending = new AbortController();
    const userMessage = { role: "user", parts: [question] };
    message("You", question);
    const reply = message("Ask Nitin");
    submit.hidden = true;
    reset.disabled = true;
    cancel.hidden = false;
    questionInput.value = "";
    statusLine.textContent = "Ask Nitin is typing…";
    try {
        const response = await fetch(askForm.dataset.endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": askForm.elements.csrfmiddlewaretoken.value },
            body: JSON.stringify({ messages: [...turns, userMessage] }),
            signal: pending.signal,
        });
        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.message || "The assistant is unavailable. Please try again.");
        }
        const answer = await readEvents(response, reply);
        turns.push(userMessage, { role: "model", parts: [answer] });
        if (turns.length > 6) turns.splice(0, 2);
        statusLine.textContent = "";
        announcement.textContent = "Ask Nitin said: " + answer;
    } catch (error) {
        if (!reply.textContent) reply.closest(".chat-line").remove();
        statusLine.textContent = error.name === "AbortError" ? "Reply stopped." : error.message;
        if (!questionInput.value) questionInput.value = question;
    } finally {
        pending = undefined;
        reset.disabled = false;
        submit.hidden = false;
        cancel.hidden = true;
        if (document.activeElement === document.body || document.activeElement === cancel) questionInput.focus();
    }
});
