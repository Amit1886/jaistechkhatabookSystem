// Basic validation & confirm before submit
document.getElementById("editPartyForm").addEventListener("submit", function(e) {
    const name = document.querySelector("input[name='name']").value.trim();
    const mobile = document.querySelector("input[name='mobile']").value.trim();

    if (name === "" || mobile === "") {
        const msg = (typeof gettext === "function") ? gettext("Name and Mobile are mandatory fields.") : "Name and Mobile are mandatory fields.";
        alert(msg);
        e.preventDefault();
    }

    return true;
});
