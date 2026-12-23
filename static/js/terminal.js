const terminal = document.querySelector("[data-terminal]");
const terminalForm = terminal.querySelector("form");
const commandInput = terminalForm.elements.command;
const terminalOutput = terminal.querySelector(".terminal-output");
const skills = JSON.parse(document.querySelector("#terminal-skills").textContent);
const destinations = new Map(
    Array.from(document.querySelectorAll("[data-destination]"), (link) => [link.dataset.destination, link]),
);
const history = [];
let historyIndex = 0;
let draft = "";

function print(text) {
    const line = document.createElement("p");
    line.textContent = text;
    terminalOutput.append(line);
    if (terminalOutput.children.length > 60) {
        terminalOutput.firstElementChild.remove();
    }
    terminalOutput.scrollTop = terminalOutput.scrollHeight;
}

const commands = new Map([
    ["help", () => print("Commands: help, about, skills, projects, contact, goto <section>, open resume, sudo hire nitin, clear")],
    ["about", () => print("Nitin Daswani builds Python backends, Django applications, and AI tools.")],
    ["skills", () => print(skills.join(", ") || "Python, Django, and AI.")],
    ["projects", () => destinations.get("projects").click()],
    ["contact", () => destinations.get("contact").click()],
    ["open resume", openResume],
    ["download resume", openResume],
    ["sudo hire nitin", () => print("Ready to talk? Type contact to get in touch.")],
    ["clear", () => terminalOutput.replaceChildren()],
]);

function openResume() {
    print("Opening résumé in a new tab…");
    destinations.get("resume").click();
}

terminal.hidden = false;
terminalForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const raw = commandInput.value.trim();
    if (!raw) return;
    const command = raw.toLowerCase().replace(/\s+/g, " ");
    history.push(raw);
    if (history.length > 40) history.shift();
    historyIndex = history.length;
    draft = "";
    commandInput.value = "";
    commandInput.focus();
    print("guest@nitin:~$ " + raw);

    if (commands.has(command)) {
        commands.get(command)();
    } else if (command.startsWith("goto ")) {
        const section = command.slice(5);
        const link = destinations.get(section);
        if (link) link.click();
        else print("Section not found. Try hero, story, experience, skills, projects, education, achievements, ask-nitin, or contact.");
    } else {
        print("Unknown command. Type help for the available commands.");
    }
});

commandInput.addEventListener("keydown", (event) => {
    if (!["ArrowUp", "ArrowDown"].includes(event.key) || !history.length) return;
    event.preventDefault();
    if (historyIndex === history.length) draft = commandInput.value;
    historyIndex = Math.min(history.length, Math.max(0, historyIndex + (event.key === "ArrowUp" ? -1 : 1)));
    commandInput.value = history[historyIndex] ?? draft;
    commandInput.setSelectionRange(commandInput.value.length, commandInput.value.length);
});
