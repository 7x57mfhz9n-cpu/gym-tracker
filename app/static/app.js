function toggleCustomName(selectEl) {
  const block = selectEl.closest(".exercise-block");
  const input = block.querySelector(".custom-name-input");
  if (selectEl.value === "custom") {
    input.style.display = "block";
  } else {
    input.style.display = "none";
    input.value = "";
  }
}

function nextSetIndex(block) {
  const rows = block.querySelectorAll(".sets-body tr");
  let max = -1;
  rows.forEach((r) => {
    const idx = parseInt(r.getAttribute("data-set-index"), 10);
    if (idx > max) max = idx;
  });
  return max + 1;
}

function addSetRow(btn) {
  const block = btn.closest(".exercise-block");
  const eidx = block.getAttribute("data-index");
  const sidx = nextSetIndex(block);
  const tbody = block.querySelector(".sets-body");
  const tr = document.createElement("tr");
  tr.setAttribute("data-set-index", sidx);
  tr.innerHTML = `
    <td class="set-num">${sidx + 1}</td>
    <td><input type="number" step="1" name="entries-${eidx}-set-${sidx}-reps"></td>
    <td><input type="number" step="0.5" name="entries-${eidx}-set-${sidx}-load"></td>
    <td><input type="number" step="1" min="0" max="5" name="entries-${eidx}-set-${sidx}-rir"></td>
    <td><button type="button" class="link-btn" onclick="removeSetRow(this)">x</button></td>
  `;
  tbody.appendChild(tr);
}

function removeSetRow(btn) {
  btn.closest("tr").remove();
}

function removeBlock(btn) {
  btn.closest(".exercise-block").remove();
}

document.addEventListener("DOMContentLoaded", () => {
  const addExerciseBtn = document.getElementById("add-exercise-btn");
  if (!addExerciseBtn) return;

  addExerciseBtn.addEventListener("click", () => {
    const template = document.getElementById("exercise-block-template");
    const container = document.getElementById("exercise-blocks");
    const idx = window.NEXT_BLOCK_INDEX++;
    const html = template.innerHTML.replaceAll("__EIDX__", idx);
    const wrapper = document.createElement("div");
    wrapper.innerHTML = html;
    container.appendChild(wrapper.querySelector(".exercise-block"));
  });
});
