(() => {
    const open = document.getElementById("open-room");
    if (location.hash && open) {
        const token = location.hash.slice(1);
        history.replaceState(null, "", location.pathname);
        open.elements.token.value = token;
        document.getElementById("join-panel").hidden = true;
        open.submit();
        return;
    }
    const input = document.getElementById("skill");
    if (!input) return;
    const list = document.getElementById("skills");
    function addSkill() {
        const value = input.value.trim();
        if (!value) return;
        const saved = [...list.querySelectorAll("input")];
        if (saved.length >= 30) return;
        if (!saved.some(i => i.value.toLowerCase() === value.toLowerCase())) {
            const li = document.createElement("li");
            const field = document.createElement("input");
            field.type = "hidden";
            field.name = "skills";
            field.value = value;
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = value + " ×";
            li.append(button, field);
            list.append(li);
        }
        input.value = "";
        input.focus();
    }
    document.getElementById("add-skill").addEventListener("click", addSkill);
    input.addEventListener("keydown", e => {
        if (["Enter", ","].includes(e.key) && !e.isComposing) { e.preventDefault(); addSkill(); }
    });
    list.addEventListener("click", e => e.target.closest("button")?.closest("li")?.remove());
    const existingPhoto = document.querySelector(".avatar img");
    if (existingPhoto) {
        existingPhoto.addEventListener("error", () => existingPhoto.remove());
        if (existingPhoto.complete && !existingPhoto.naturalWidth) existingPhoto.remove();
    }
    const picker = document.querySelector('input[name="photo"]');
    let preview;
    picker.addEventListener("change", () => {
        const file = picker.files[0];
        if (!file || file.size > 8 * 1024 * 1024) return;
        if (preview) URL.revokeObjectURL(preview);
        preview = URL.createObjectURL(file);
        const img = new Image();
        img.alt = "";
        img.src = preview;
        document.querySelector(".avatar").replaceChildren(img);
    });
})();
