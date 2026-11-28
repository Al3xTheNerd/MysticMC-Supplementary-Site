(function () {
    "use strict";

    // The weights and conditions below come from the vanilla Java 26.1.2 loot tables.
    const loot = {
        fish: [
            { name: "Cod", weight: 60 },
            { name: "Salmon", weight: 25 },
            { name: "Tropical Fish", weight: 2 },
            { name: "Pufferfish", weight: 13 }
        ],
        junk: [
            { name: "Lily Pad", weight: 17 },
            { name: "Leather Boots", weight: 10, detail: "Damaged" },
            { name: "Leather", weight: 10 },
            { name: "Bone", weight: 10 },
            { name: "Water Bottle", weight: 10 },
            { name: "String", weight: 5 },
            { name: "Fishing Rod", weight: 2, detail: "Damaged, unenchanted" },
            { name: "Bowl", weight: 10 },
            { name: "Stick", weight: 5 },
            { name: "10 Ink Sacs", weight: 1 },
            { name: "Tripwire Hook", weight: 10 },
            { name: "Rotten Flesh", weight: 10 }
        ],
        treasure: [
            { name: "Name Tag", weight: 1 },
            { name: "Saddle", weight: 1 },
            { name: "Bow", weight: 1, detail: "Enchanted and damaged" },
            { name: "Fishing Rod", weight: 1, detail: "Enchanted and damaged" },
            { name: "Enchanted Book", weight: 1 },
            { name: "Nautilus Shell", weight: 1 }
        ]
    };

    const categories = [
        { key: "fish", label: "Fish", css: "bg-info" },
        { key: "junk", label: "Junk", css: "bg-warning" },
        { key: "treasure", label: "Treasure", css: "bg-success" }
    ];

    function categoryChances(luckOfTheSea, potion, openWater) {
        const luck = luckOfTheSea + potion;
        const weights = {
            fish: Math.max(0, 85 - luck),
            junk: Math.max(0, 10 - 2 * luck),
            treasure: openWater ? 5 + 2 * luck : 0
        };
        const total = weights.fish + weights.junk + weights.treasure;
        return {
            luck,
            weights,
            probabilities: {
                fish: weights.fish / total,
                junk: weights.junk / total,
                treasure: weights.treasure / total
            }
        };
    }

    function countdownExpectations(raining) {
        const expected = [0];
        for (let ticks = 1; ticks <= 600; ticks++) {
            expected[ticks] = 1 + (raining ?
                0.75 * expected[ticks - 1] + 0.25 * expected[Math.max(0, ticks - 2)] :
                expected[ticks - 1]);
        }
        return expected;
    }

    function averageBiteSeconds(lure, raining) {
        const expected = countdownExpectations(raining);
        let approachTicks = 0;
        for (let roll = 20; roll <= 80; roll++) approachTicks += expected[roll];
        const averageApproach = approachTicks / 61;

        // Paper 26.1.2's FishingHook patch prevents the infinite reroll when
        // the Lure reduction reaches the configured maximum wait (600 ticks).
        // It sets the wait timer to one tick for Lure 6 and above.
        if (100 * lure >= 600) {
            return (1 + expected[1] + averageApproach) / 20;
        }

        let validRolls = 0;
        let waitTicks = 0;
        // Paper's default wait roll includes both 100 and 600. Below Lure 6,
        // a zero or negative timer is retried on the next tick.
        for (let roll = 100; roll <= 600; roll++) {
            const remaining = roll - 100 * lure;
            if (remaining > 0) {
                validRolls++;
                waitTicks += expected[remaining];
            }
        }

        const averageWait = waitTicks / validRolls;
        const averageRerollTicks = 501 / validRolls;
        return (averageRerollTicks + averageWait + averageApproach) / 20;
    }

    function itemChances(categoryProbability, items, jungle) {
        const total = items.reduce((sum, item) => sum + item.weight, 0) + (jungle ? 10 : 0);
        return items.map(item => ({ ...item, probability: categoryProbability * item.weight / total }));
    }

    const percent = probability => (probability * 100).toFixed(probability > 0 && probability < 0.0001 ? 4 : 2) + "%";
    const oneIn = probability => probability ? "1 in " + (1 / probability).toLocaleString(undefined, { maximumFractionDigits: 1 }) : "—";

    function render() {
        const sea = Number(document.getElementById("fishing-luck-sea").value);
        const lure = Number(document.getElementById("fishing-lure").value);
        const potion = Number(document.getElementById("fishing-potion").value);
        const raining = document.getElementById("fishing-rain").checked;
        const openWater = document.getElementById("fishing-open-water").checked;

        for (const [id, value] of [["luck-sea", sea], ["lure", lure], ["potion", potion]]) {
            document.getElementById("fishing-" + id + "-value").textContent = value;
        }

        const result = categoryChances(sea, potion, openWater);
        const seconds = averageBiteSeconds(lure, raining);
        const paperNote = document.getElementById("fishing-paper-note");
        document.getElementById("fishing-time").textContent = seconds.toFixed(1) + " s";
        document.getElementById("fishing-rate").textContent = Math.round(3600 / seconds).toLocaleString();
        document.getElementById("fishing-time-detail").textContent = "From settled bobber to bite";
        paperNote.textContent = "When the Lure reduction reaches the maximum wait, Paper starts the wait countdown at one tick. Lure 6 and 7 therefore have the same average bite time with default Paper settings.";
        paperNote.hidden = lure < 6;

        document.getElementById("fishing-categories").innerHTML = categories.map(category => {
            const chance = result.probabilities[category.key];
            return `<div class="mb-3"><div class="d-flex justify-content-between text-info mb-1"><strong>${category.label}</strong><strong>${percent(chance)}</strong></div><div class="progress" role="img" aria-label="${category.label}: ${percent(chance)}"><div class="progress-bar ${category.css}" style="width:${chance * 100}%"></div></div></div>`;
        }).join("");
        document.getElementById("fishing-weights").textContent = `Total luck ${result.luck} · Effective weights: fish ${result.weights.fish}, junk ${result.weights.junk}, treasure ${result.weights.treasure}.`;

        document.getElementById("fishing-loot-tables").innerHTML = categories.map(category => {
            const rows = itemChances(result.probabilities[category.key], loot[category.key], false);
            return `<div class="col-12 col-md-6 col-xl-4"><section class="card h-100 text-white bg-dark border-white"><h3 class="card-header border-white">${category.label} <span class="text-info">(${percent(result.probabilities[category.key])})</span></h3><div class="card-body"><div class="table-responsive"><table class="table table-dark table-striped table-sm align-middle mb-0"><thead><tr><th scope="col">Item</th><th scope="col" class="text-end">Chance</th><th scope="col" class="text-end">Odds</th></tr></thead><tbody>${rows.map(item => `<tr><td>${item.name}${item.detail ? `<div class="text-white-50 small">${item.detail}</div>` : ""}</td><td class="text-end text-nowrap">${percent(item.probability)}</td><td class="text-end text-nowrap">${oneIn(item.probability)}</td></tr>`).join("")}</tbody></table></div></div></section></div>`;
        }).join("");

        const bamboo = result.probabilities.junk * 10 / 110;
        document.getElementById("fishing-jungle-note").textContent = `Jungle, sparse jungle, and bamboo jungle biomes add Bamboo to the junk pool (weight 10). There, Bamboo has a ${percent(bamboo)} chance per catch (${oneIn(bamboo)}), and the other junk item odds use a pool total of 110 instead of 100.`;
    }

    if (typeof module !== "undefined" && module.exports) {
        module.exports = { categoryChances, averageBiteSeconds, itemChances, loot };
    }
    if (typeof document !== "undefined" && document.getElementById("fishing-lure")) {
        document.querySelectorAll("#fishing-luck-sea, #fishing-lure, #fishing-potion, #fishing-rain, #fishing-open-water")
            .forEach(input => input.addEventListener("input", render));
        render();
    }
})();
