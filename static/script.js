document.addEventListener("DOMContentLoaded", function () {

    // Show selected dataset filename
    const fileInput = document.querySelector('input[name="dataset"]');

    if (fileInput) {
        fileInput.addEventListener("change", function () {

            const uploadBox = document.querySelector(".upload-box");
            const file = this.files[0];

            if (file && uploadBox) {
                uploadBox.querySelector("h3").textContent = file.name;
                uploadBox.querySelector("p").textContent =
                    "Dataset selected successfully";
            }

        });
    }

    // Loading animation when forms are submitted
    const forms = document.querySelectorAll("form");

    forms.forEach(function (form) {

        form.addEventListener("submit", function () {

            const button = form.querySelector(".primary-btn");

            if (button) {
                button.textContent = "Processing... Please wait";
                button.disabled = true;
                button.style.opacity = "0.7";
            }

        });

    });

    // Smooth scrolling to analysis dashboard
    const resultsSection = document.querySelector(".results-section");

    if (resultsSection) {
        resultsSection.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

});