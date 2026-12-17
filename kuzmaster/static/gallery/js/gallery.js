(function () {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function clamp(value, min, max) {
    return Math.min(Math.max(value, min), max);
  }

  function setupRail({ rail, prevButton, nextButton, counter, progress }) {
    const slides = Array.from(rail.querySelectorAll(".slide"));
    const total = slides.length;

    if (total === 0) return;

    let step = 0;
    let firstCenter = 0;
    let currentIndex = 0;
    let updateFrame = 0;
    let drag = null;
    let suppressClick = false;

    const measure = () => {
      if (total < 2) {
        step = 0;
        firstCenter = 0;
        return;
      }

      const railRect = rail.getBoundingClientRect();
      const firstRect = slides[0].getBoundingClientRect();
      const secondRect = slides[1].getBoundingClientRect();

      step = secondRect.left - firstRect.left;
      firstCenter =
        rail.scrollLeft +
        (firstRect.left - railRect.left - rail.clientLeft) +
        firstRect.width / 2 -
        rail.clientWidth / 2;
    };

    const indexFromScroll = () => {
      if (step <= 0) return 0;
      return clamp(
        Math.round((rail.scrollLeft - firstCenter) / step),
        0,
        total - 1,
      );
    };

    const scrollToIndex = (index, behavior = "smooth") => {
      const target = clamp(index, 0, total - 1);
      const left = firstCenter + target * step;

      if (behavior === "auto" || reducedMotion.matches) {
        rail.scrollLeft = left;
        return;
      }

      rail.scrollTo({ left, behavior });
    };

    const update = () => {
      currentIndex = indexFromScroll();

      const maxScroll = rail.scrollWidth - rail.clientWidth;
      const ratio =
        maxScroll > 0 ? clamp(rail.scrollLeft / maxScroll, 0, 1) : 1;

      progress.style.transform = `scaleX(${ratio})`;
      counter.textContent = `${String(currentIndex + 1).padStart(2, "0")} / ${String(
        total,
      ).padStart(2, "0")}`;

      prevButton.disabled = currentIndex <= 0;
      nextButton.disabled = currentIndex >= total - 1;
    };

    const requestUpdate = () => {
      if (updateFrame) return;

      updateFrame = requestAnimationFrame(() => {
        updateFrame = 0;
        update();
      });
    };

    const go = (direction) => {
      update();
      scrollToIndex(currentIndex + direction);
    };

    prevButton.addEventListener("click", () => go(-1));
    nextButton.addEventListener("click", () => go(1));
    rail.addEventListener("scroll", requestUpdate, { passive: true });

    rail.addEventListener("keydown", (event) => {
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        go(-1);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        go(1);
      } else if (event.key === "Home") {
        event.preventDefault();
        scrollToIndex(0);
      } else if (event.key === "End") {
        event.preventDefault();
        scrollToIndex(total - 1);
      }
    });

    rail.addEventListener("pointerdown", (event) => {
      if (event.pointerType !== "mouse" || event.button !== 0) return;
      if (event.target.closest("button, a")) return;

      drag = {
        pointerId: event.pointerId,
        startX: event.clientX,
        startScroll: rail.scrollLeft,
        moved: false,
      };

      rail.setPointerCapture(event.pointerId);
      rail.classList.add("is-dragging");
      rail.style.scrollSnapType = "none";
    });

    rail.addEventListener("pointermove", (event) => {
      if (!drag || event.pointerId !== drag.pointerId) return;

      const distance = event.clientX - drag.startX;

      if (Math.abs(distance) > 3) {
        drag.moved = true;
      }

      if (!drag.moved) return;

      event.preventDefault();
      rail.scrollLeft = drag.startScroll - distance;
    });

    const finishDrag = (event) => {
      if (!drag || event.pointerId !== drag.pointerId) return;

      const moved = drag.moved;
      drag = null;

      rail.classList.remove("is-dragging");
      rail.style.scrollSnapType = "";

      if (rail.hasPointerCapture(event.pointerId)) {
        rail.releasePointerCapture(event.pointerId);
      }

      if (!moved) return;

      suppressClick = true;
      window.setTimeout(() => {
        suppressClick = false;
      }, 0);

      measure();
      scrollToIndex(indexFromScroll());
    };

    rail.addEventListener("pointerup", finishDrag);
    rail.addEventListener("pointercancel", finishDrag);
    rail.addEventListener("lostpointercapture", finishDrag);

    rail.addEventListener(
      "click",
      (event) => {
        if (!suppressClick) return;

        suppressClick = false;
        event.preventDefault();
        event.stopPropagation();
      },
      true,
    );

    const resizeObserver = new ResizeObserver(() => {
      measure();
      scrollToIndex(currentIndex, "auto");
      update();
    });

    resizeObserver.observe(rail);

    measure();
    update();
  }

  function initRails() {
    document.querySelectorAll(".theme").forEach((section) => {
      const rail = section.querySelector(".rail");
      if (!rail) return;

      setupRail({
        rail,
        prevButton: section.querySelector(".rail-button--prev"),
        nextButton: section.querySelector(".rail-button--next"),
        counter: section.querySelector(".theme__counter"),
        progress: section.querySelector(".theme__progress-bar"),
      });
    });
  }

  function initBrandFilter() {
    const brandSelect = document.getElementById("brand-select");
    const modelSelect = document.getElementById("model-select");

    if (!brandSelect || !modelSelect) return;

    brandSelect.addEventListener("change", function () {
      const brandId = this.value;

      if (!brandId) {
        modelSelect.innerHTML = '<option value="">Все модели</option>';
        return;
      }

      fetch(`/gallery/load-models/?brand_id=${encodeURIComponent(brandId)}`)
        .then((response) => response.json())
        .then((models) => {
          modelSelect.innerHTML = '<option value="">Все модели</option>';
          models.forEach((model) => {
            const option = document.createElement("option");
            option.value = model.id;
            option.textContent = model.name;
            modelSelect.appendChild(option);
          });
        });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initRails();
    initBrandFilter();
  });
})();
