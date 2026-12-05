
const cardUpload = document.getElementById("cardUpload");
const cardPreview = document.getElementById("cardPreview");
const identifyButton = document.getElementById("identifyButton");
const statusMessage = document.getElementById("statusMessage");

const pokemonName = document.getElementById("pokemonName");
const cardSet = document.getElementById("cardSet");
const cardNumber = document.getElementById("cardNumber");
const cardRarity = document.getElementById("cardRarity");

// Backend connection
const BACKEND_URL = "/identify";

let previewURL = null;

// Reset card information
function resetCardInformation() {
    pokemonName.textContent = "Not identified";
    cardSet.textContent = "Not identified";
    cardNumber.textContent = "Not identified";
    cardRarity.textContent = "Not identified";
}

// Upload and preview Pokemon card
cardUpload.addEventListener("change", function () {
    const file = cardUpload.files[0];

    resetCardInformation();
    statusMessage.textContent = "";

    if (previewURL) {
        URL.revokeObjectURL(previewURL);
        previewURL = null;
    }

    if (!file) {
        cardPreview.removeAttribute("src");
        cardPreview.style.display = "none";
        return;
    }

    if (!file.type.startsWith("image/")) {
        cardUpload.value = "";
        cardPreview.style.display = "none";
        statusMessage.textContent =
            "Please select an image file.";
        return;
    }

    previewURL = URL.createObjectURL(file);
    cardPreview.src = previewURL;
    cardPreview.style.display = "block";
});

// Identify Pokemon card
identifyButton.addEventListener("click", async function () {
    const file = cardUpload.files[0];

    if (!file) {
        statusMessage.textContent =
            "Please upload a Pokémon card image first.";
        return;
    }

    resetCardInformation();

    const formData = new FormData();
    formData.append("image", file);

    identifyButton.disabled = true;
    statusMessage.textContent =
        "Identifying Pokémon card...";

    try {
        const response = await fetch(BACKEND_URL, {
            method: "POST",
            body: formData
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "Backend returned an error.");
        }

        pokemonName.textContent = data.name ?? "Unknown";
        cardSet.textContent = data.set ?? "Unknown";
        cardNumber.textContent = data.number ?? "Unknown";
        cardRarity.textContent = data.rarity ?? "Unknown";

        statusMessage.textContent =
            "Card identification completed!";

    } catch (error) {
        statusMessage.textContent = error.message === "Failed to fetch"
            ? "Could not connect to the backend. Is Flask running?"
            : error.message;

        console.error("Identification error:", error);

    } finally {
        identifyButton.disabled = false;
    }
});
