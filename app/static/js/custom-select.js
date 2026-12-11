/* Global Custom Popup Selection System (Shared across all PATHMATE pages) */

(function () {
  function initCustomSelectModal() {
    var modal = document.getElementById("custom-select-modal");
    if (!modal || !window.PATHMATE) return;

    var titleEl = document.getElementById("custom-select-modal-title");
    var subtitleEl = document.getElementById("custom-select-modal-subtitle");
    var controlsEl = document.getElementById("custom-select-controls");
    var searchWrapEl = document.getElementById("custom-select-search-wrap");
    var searchInputEl = document.getElementById("custom-select-search-input");
    var searchClearEl = document.getElementById("custom-select-search-clear");
    var countBadgeEl = document.getElementById("custom-select-count-badge");
    var gridEl = document.getElementById("custom-select-grid");
    var emptyEl = document.getElementById("custom-select-empty");
    var clearBtn = document.getElementById("custom-select-clear-btn");
    var cancelBtn = document.getElementById("custom-select-cancel-btn");
    var applyBtn = document.getElementById("custom-select-apply-btn");

    var activeSelect = null;
    var activeTrigger = null;
    var pendingValue = "";
    var emptyResetValue = "";
    var hasEmptyOption = false;

    function isSingleClickMode() {
      return Boolean(activeSelect && activeSelect.getAttribute("data-select-single-click") === "true");
    }

    function getCleanFieldLabel(select) {
      var explicitTitle = select.getAttribute("data-select-label");
      if (explicitTitle) return explicitTitle.trim();
      var label = null;
      if (select.id) {
        try {
          label = document.querySelector('label[for="' + CSS.escape(select.id) + '"]');
        } catch (err) {
          label = document.querySelector('label[for="' + select.id + '"]');
        }
      }
      if (label) {
        var text = (label.textContent || "").replace(/\s+/g, " ").trim();
        if (text) return text;
      }
      return select.getAttribute("aria-label") || "Option";
    }

    function stripOptionalSuffix(label) {
      return label.replace(/\s*\(optional\)\s*$/i, "").trim();
    }

    function getLabelIconNode(select) {
      var iconName = select.getAttribute("data-select-icon");
      if (iconName) {
        var tmp = document.createElement("span");
        tmp.innerHTML = window.PATHMATE.svgIcon(iconName, 15);
        return tmp.firstElementChild;
      }
      if (!select.id) return null;
      var label = null;
      try {
        label = document.querySelector('label[for="' + CSS.escape(select.id) + '"]');
      } catch (err) {
        label = document.querySelector('label[for="' + select.id + '"]');
      }
      if (!label) return null;
      var svg = label.querySelector("svg.icon");
      return svg ? svg.cloneNode(true) : null;
    }

    function readSelectOptions(select) {
      return Array.from(select.options || []).map(function (opt) {
        return {
          value: opt.value,
          label: (opt.textContent || "").trim(),
          disabled: Boolean(opt.disabled),
        };
      });
    }

    function syncTriggerState(select) {
      var trigger = select._pmTrigger;
      if (!trigger) return;
      var textEl = trigger.querySelector(".pm-select-trigger-text");
      var options = readSelectOptions(select);
      var selectedOpt = null;
      for (var i = 0; i < options.length; i += 1) {
        if (options[i].value === select.value) {
          selectedOpt = options[i];
          break;
        }
      }
      if (!selectedOpt && options.length) {
        selectedOpt = options[0];
      }

      var displayLabel = selectedOpt ? selectedOpt.label : "Select option...";
      var isEmptyVal = !selectedOpt || selectedOpt.value === "";
      var looksLikePlaceholder = isEmptyVal && /^(select|choose)\b/i.test(displayLabel);

      if (textEl) textEl.textContent = displayLabel;
      trigger.classList.toggle("has-value", !isEmptyVal);
      trigger.classList.toggle("is-placeholder", looksLikePlaceholder);
      trigger.classList.toggle("is-neutral", isEmptyVal && !looksLikePlaceholder);
      trigger.disabled = Boolean(select.disabled);
      trigger.setAttribute(
        "aria-label",
        getCleanFieldLabel(select) + ": " + displayLabel + ". Press Enter or click to choose."
      );
    }

    function updateModalOptionHighlights() {
      if (!gridEl) return;
      gridEl.querySelectorAll(".select-option").forEach(function (optBtn) {
        var isSelected = optBtn.getAttribute("data-value") === pendingValue;
        optBtn.classList.toggle("is-selected", isSelected);
        optBtn.setAttribute("aria-selected", isSelected ? "true" : "false");
      });
    }

    function filterModalOptions() {
      if (!gridEl) return;
      var raw = searchInputEl ? searchInputEl.value.trim() : "";
      var query = raw.toLowerCase().replace(/\s+/g, " ");
      if (searchClearEl) {
        searchClearEl.style.display = raw.length ? "grid" : "none";
      }
      var visible = 0;
      gridEl.querySelectorAll(".select-option").forEach(function (optBtn) {
        var text = (optBtn.getAttribute("data-label") || "").toLowerCase();
        var match = window.PATHMATE.matchesSearchQuery(text, query);
        optBtn.style.display = match ? "" : "none";
        if (match) visible += 1;
      });
      if (countBadgeEl) {
        countBadgeEl.textContent = visible + (visible === 1 ? " option" : " options");
      }
      if (emptyEl) {
        emptyEl.style.display = visible === 0 ? "block" : "none";
      }
    }

    function closeCustomSelectModal(restoreFocus) {
      if (activeTrigger) {
        activeTrigger.setAttribute("aria-expanded", "false");
      }
      window.PATHMATE.closeModal("custom-select-modal");
      var triggerToFocus = activeTrigger;
      activeSelect = null;
      activeTrigger = null;
      if (restoreFocus && triggerToFocus) {
        setTimeout(function () {
          if (!document.querySelector(".modal-overlay.is-open")) {
            triggerToFocus.focus();
          }
        }, 0);
      }
    }

    function applySelection() {
      if (!activeSelect) {
        closeCustomSelectModal(false);
        return;
      }
      var targetSelect = activeSelect;
      var targetTrigger = activeTrigger;
      var prevValue = targetSelect.value;
      var nextValue = pendingValue;

      targetSelect.value = nextValue;
      syncTriggerState(targetSelect);
      closeCustomSelectModal(false);

      if (prevValue !== nextValue) {
        targetSelect.dispatchEvent(new Event("input", { bubbles: true }));
        targetSelect.dispatchEvent(new Event("change", { bubbles: true }));
      }

      if (targetTrigger) {
        setTimeout(function () {
          if (!document.querySelector(".modal-overlay.is-open")) {
            targetTrigger.focus();
          }
        }, 20);
      }
    }

    function openForSelect(select) {
      if (!select || select.disabled) return;
      activeSelect = select;
      activeTrigger = select._pmTrigger || null;

      var rawLabel = getCleanFieldLabel(select);
      var cleanLabel = stripOptionalSuffix(rawLabel);
      var titleText = select.getAttribute("data-select-title") || ("Select " + cleanLabel);
      var subtitleText =
        select.getAttribute("data-select-subtitle") ||
        ("Choose an option for " + cleanLabel.toLowerCase());

      if (titleEl) titleEl.textContent = titleText;
      if (subtitleEl) subtitleEl.textContent = subtitleText;

      var allOptions = readSelectOptions(select);
      emptyResetValue = "";
      hasEmptyOption = false;
      var displayOptions = [];

      for (var i = 0; i < allOptions.length; i += 1) {
        var opt = allOptions[i];
        if (opt.value === "") {
          if (!hasEmptyOption) {
            hasEmptyOption = true;
            emptyResetValue = "";
          }
          // Skip pure instruction placeholders (e.g. "Select level..."); keep meaningful All/Any/Prefer options
          if (/^(select|choose)\b/i.test(opt.label)) {
            continue;
          }
        }
        displayOptions.push(opt);
      }

      pendingValue = select.value;

      var searchableAttr = select.getAttribute("data-select-searchable");
      var isSearchable =
        searchableAttr === "true" || (searchableAttr !== "false" && displayOptions.length > 7);

      if (controlsEl && searchWrapEl) {
        searchWrapEl.style.display = isSearchable ? "flex" : "none";
        controlsEl.style.display = isSearchable ? "flex" : "none";
      }
      if (clearBtn) {
        clearBtn.style.display = hasEmptyOption ? "inline-flex" : "none";
      }
      if (applyBtn) {
        applyBtn.style.display = isSingleClickMode() ? "none" : "";
      }

      if (searchInputEl) searchInputEl.value = "";
      var esc = window.PATHMATE.escapeHtml;
      gridEl.innerHTML = displayOptions
        .map(function (opt) {
          var selected = opt.value === pendingValue;
          var disabledAttr = opt.disabled ? " disabled" : "";
          return (
            '<button type="button" role="option" class="select-option' +
            (selected ? " is-selected" : "") +
            '" data-value="' + esc(opt.value) +
            '" data-label="' + esc(opt.label) +
            '" aria-selected="' + (selected ? "true" : "false") + '"' +
            disabledAttr + ">" +
            '<span class="select-option-name">' + esc(opt.label) + "</span>" +
            '<span class="select-option-dot" aria-hidden="true"></span>' +
            "</button>"
          );
        })
        .join("");

      filterModalOptions();
      if (activeTrigger) activeTrigger.setAttribute("aria-expanded", "true");
      window.PATHMATE.openModal("custom-select-modal");

      setTimeout(function () {
        if (isSearchable && searchInputEl) {
          searchInputEl.focus();
        } else {
          var currentSelected = gridEl.querySelector(".select-option.is-selected") || gridEl.querySelector(".select-option");
          if (currentSelected) currentSelected.focus();
        }
      }, 50);
    }

    if (gridEl) {
      gridEl.addEventListener("click", function (e) {
        var optBtn = e.target.closest(".select-option");
        if (!optBtn || optBtn.disabled) return;
        pendingValue = optBtn.getAttribute("data-value") || "";
        updateModalOptionHighlights();
        if (isSingleClickMode()) {
          applySelection();
        }
      });

      gridEl.addEventListener("dblclick", function (e) {
        if (isSingleClickMode()) return;
        var optBtn = e.target.closest(".select-option");
        if (!optBtn || optBtn.disabled) return;
        pendingValue = optBtn.getAttribute("data-value") || "";
        updateModalOptionHighlights();
        applySelection();
      });

      gridEl.addEventListener("keydown", function (e) {
        var visible = Array.from(gridEl.querySelectorAll(".select-option:not(:disabled)")).filter(function (el) {
          return el.style.display !== "none";
        });
        if (!visible.length) return;
        var idx = visible.indexOf(document.activeElement);
        if (idx === -1) return;
        var nextIdx = -1;
        if (e.key === "ArrowDown" || e.key === "ArrowRight") nextIdx = Math.min(visible.length - 1, idx + 1);
        else if (e.key === "ArrowUp" || e.key === "ArrowLeft") nextIdx = Math.max(0, idx - 1);
        else if (e.key === "Home") nextIdx = 0;
        else if (e.key === "End") nextIdx = visible.length - 1;
        if (nextIdx !== -1) {
          e.preventDefault();
          visible[nextIdx].focus();
        }
      });
    }

    if (searchInputEl) {
      searchInputEl.addEventListener("input", filterModalOptions);
      searchInputEl.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && searchInputEl.value.trim()) {
          e.stopPropagation();
          searchInputEl.value = "";
          filterModalOptions();
        } else if (e.key === "ArrowDown" && gridEl) {
          var firstOpt = Array.from(gridEl.querySelectorAll(".select-option:not(:disabled)")).find(function (el) {
            return el.style.display !== "none";
          });
          if (firstOpt) {
            e.preventDefault();
            firstOpt.focus();
          }
        } else if (e.key === "Enter") {
          e.preventDefault();
        }
      });
    }

    if (searchClearEl && searchInputEl) {
      searchClearEl.addEventListener("click", function () {
        searchInputEl.value = "";
        filterModalOptions();
        searchInputEl.focus();
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        pendingValue = emptyResetValue;
        updateModalOptionHighlights();
        if (isSingleClickMode()) {
          applySelection();
        }
      });
    }

    if (applyBtn) {
      applyBtn.addEventListener("click", applySelection);
    }

    if (cancelBtn) {
      cancelBtn.addEventListener("click", function () {
        closeCustomSelectModal(true);
      });
    }

    modal.addEventListener("click", function (e) {
      if (e.target === modal && activeTrigger) {
        activeTrigger.setAttribute("aria-expanded", "false");
        activeSelect = null;
        activeTrigger = null;
      }
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && modal.classList.contains("is-open") && activeTrigger) {
        var triggerToFocus = activeTrigger;
        activeTrigger.setAttribute("aria-expanded", "false");
        activeSelect = null;
        activeTrigger = null;
        setTimeout(function () {
          if (!document.querySelector(".modal-overlay.is-open")) {
            triggerToFocus.focus();
          }
        }, 0);
      }
    });

    function enhanceSelect(select) {
      if (!select || select.tagName !== "SELECT") return;
      if (select.dataset.pmCustomSelect === "1" || select.getAttribute("data-native-select") === "true") return;
      select.dataset.pmCustomSelect = "1";

      var wrap = document.createElement("div");
      wrap.className = "pm-select-wrap";
      select.parentNode.insertBefore(wrap, select);
      wrap.appendChild(select);

      select.classList.add("pm-select-backing");
      select.tabIndex = -1;
      select.setAttribute("aria-hidden", "true");
      select.addEventListener("mousedown", function (e) {
        e.preventDefault();
      });

      var trigger = document.createElement("button");
      trigger.type = "button";
      trigger.className = "pm-select-trigger";
      if (select.id) trigger.id = select.id + "-trigger";
      trigger.setAttribute("aria-haspopup", "dialog");
      trigger.setAttribute("aria-expanded", "false");
      trigger.setAttribute("aria-controls", "custom-select-modal");

      var iconNode = getLabelIconNode(select);
      if (iconNode) {
        var iconSpan = document.createElement("span");
        iconSpan.className = "pm-select-trigger-icon";
        iconSpan.setAttribute("aria-hidden", "true");
        iconSpan.appendChild(iconNode);
        trigger.appendChild(iconSpan);
      }

      var textSpan = document.createElement("span");
      textSpan.className = "pm-select-trigger-text";
      trigger.appendChild(textSpan);

      var chevronSpan = document.createElement("span");
      chevronSpan.className = "pm-select-trigger-chevron";
      chevronSpan.setAttribute("aria-hidden", "true");
      chevronSpan.innerHTML = window.PATHMATE.svgIcon("chevron-down", 16);
      trigger.appendChild(chevronSpan);

      wrap.appendChild(trigger);
      select._pmTrigger = trigger;
      syncTriggerState(select);

      trigger.addEventListener("click", function () {
        openForSelect(select);
      });

      trigger.addEventListener("keydown", function (e) {
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
          e.preventDefault();
          openForSelect(select);
        }
      });

      if (select.id) {
        var assocLabel = null;
        try {
          assocLabel = document.querySelector('label[for="' + CSS.escape(select.id) + '"]');
        } catch (err) {
          assocLabel = document.querySelector('label[for="' + select.id + '"]');
        }
        if (assocLabel) {
          assocLabel.addEventListener("click", function (e) {
            e.preventDefault();
            trigger.focus();
            openForSelect(select);
          });
        }
      }

      select.addEventListener("change", function () {
        syncTriggerState(select);
      });
    }

    function enhanceAll(root) {
      var scope = root || document;
      scope.querySelectorAll("select.form-select, select").forEach(function (sel) {
        enhanceSelect(sel);
      });
    }

    document.addEventListener("reset", function (e) {
      var form = e.target;
      if (!form || !form.querySelectorAll) return;
      setTimeout(function () {
        form.querySelectorAll("select").forEach(syncTriggerState);
      }, 0);
    });

    enhanceAll(document);

    // Observe dynamic DOM additions (only elements that could contain <select>)
    if (window.MutationObserver) {
      var observer = new MutationObserver(function (mutations) {
        for (var i = 0; i < mutations.length; i += 1) {
          var target = mutations[i].target;
          if (
            target &&
            target.closest &&
            target.closest("#orbit-messages, #colleges-grid, #scholarships-grid, #sectors-grid, #toast-container")
          ) {
            continue;
          }
          var added = mutations[i].addedNodes;
          for (var j = 0; j < added.length; j += 1) {
            var node = added[j];
            if (node.nodeType !== 1) continue;
            if (node.tagName === "SELECT") {
              enhanceSelect(node);
            } else if (node.children && node.children.length && node.querySelector("select")) {
              enhanceAll(node);
            }
          }
        }
      });
      observer.observe(document.body, { childList: true, subtree: true });
    }

    window.PATHMATE.CustomSelectModal = {
      enhanceAll: enhanceAll,
      enhanceSelect: enhanceSelect,
      openForSelect: openForSelect,
      syncTrigger: syncTriggerState,
    };
  }

  document.addEventListener("DOMContentLoaded", initCustomSelectModal);
})();
