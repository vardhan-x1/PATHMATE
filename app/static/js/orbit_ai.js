/* Orbit AI Chat JS: Sanitized Markdown Rendering, Individual/Bulk Conversation Deletion, Confirmation Modal */

window.PATHMATE.registerPage("#orbit-form", function () {
  var form = document.getElementById("orbit-form");
  if (form && form.getAttribute("data-pm-init") === "1") return;
  if (form) form.setAttribute("data-pm-init", "1");
  var input = document.getElementById("orbit-input");
  var sendBtn = document.getElementById("orbit-send-btn");
  var messagesEl = document.getElementById("orbit-messages");
  var errorBanner = document.getElementById("orbit-error-banner");
  var errorTextEl = document.getElementById("orbit-error-text");
  var errorRetryBtn = document.getElementById("orbit-retry-btn");
  var errorDismissBtn = document.getElementById("orbit-error-dismiss");
  var threadList = document.getElementById("orbit-thread-list");
  var sessionCountEl = document.getElementById("orbit-session-count");
  var newBtn = document.getElementById("orbit-new-btn");
  var clearBtn = document.getElementById("orbit-clear-btn");
  var deleteAllBtn = document.getElementById("orbit-delete-all-btn");
  var activeTitleEl = document.getElementById("orbit-active-title");
  var sidebar = document.getElementById("orbit-sidebar");
  var sidebarToggle = document.getElementById("orbit-sidebar-toggle");
  var confirmAcceptBtn = document.getElementById("orbit-confirm-accept");
  var confirmTitleEl = document.getElementById("orbit-confirm-title");
  var confirmMsgEl = document.getElementById("orbit-confirm-message");
  var isSubmitting = false;
  var lastFailedRequest = null;

  if (!form || !messagesEl) return;

  function showError(msg, canRetry) {
    if (!errorBanner) return;
    if (errorTextEl) {
      errorTextEl.textContent = msg;
    } else {
      errorBanner.textContent = msg;
    }
    if (errorRetryBtn) {
      errorRetryBtn.style.display = canRetry && lastFailedRequest ? "inline-flex" : "none";
    }
    errorBanner.style.display = "flex";
  }

  function hideError() {
    if (errorBanner) errorBanner.style.display = "none";
    if (errorRetryBtn) errorRetryBtn.style.display = "none";
  }

  if (errorDismissBtn) {
    errorDismissBtn.addEventListener("click", function () {
      lastFailedRequest = null;
      hideError();
    });
  }

  if (errorRetryBtn) {
    errorRetryBtn.addEventListener("click", function () {
      if (isSubmitting || !lastFailedRequest) return;
      var pending = lastFailedRequest;
      lastFailedRequest = null;
      submitPrompt(pending.prompt, {
        reuseUserBubble: pending.userBubble,
        convId: pending.convId,
      });
    });
  }

  function autoResizeInput() {
    if (!input) return;
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 140) + "px";
  }

  if (input) {
    input.addEventListener("input", autoResizeInput);
  }

  var pendingConfirmAction = null;

  function askConfirm(title, message, actionLabel, callback) {
    if (!confirmAcceptBtn) {
      callback();
      return;
    }
    confirmTitleEl.textContent = title;
    confirmMsgEl.textContent = message;
    confirmAcceptBtn.textContent = actionLabel || "Delete";
    pendingConfirmAction = callback;
    window.PATHMATE.openModal("orbit-confirm-modal");
  }

  if (confirmAcceptBtn) {
    confirmAcceptBtn.addEventListener("click", async function () {
      var cb = pendingConfirmAction;
      pendingConfirmAction = null;
      window.PATHMATE.closeModal("orbit-confirm-modal");
      if (cb) await cb();
    });
  }

  function getActiveConvId() {
    var val = messagesEl.getAttribute("data-active-conv-id");
    return val ? Number(val) : null;
  }

  function setActiveConvId(id, title) {
    messagesEl.setAttribute("data-active-conv-id", id ? String(id) : "");
    if (activeTitleEl) {
      activeTitleEl.textContent = title || "New Career Session";
    }
    if (threadList) {
      threadList.querySelectorAll(".orbit-thread-item").forEach(function (item) {
        item.classList.toggle("is-active", Boolean(id) && Number(item.getAttribute("data-conv-id")) === Number(id));
      });
    }
  }

  function syncDeleteAllState() {
    if (!deleteAllBtn || !threadList) return;
    var count = threadList.querySelectorAll(".orbit-thread-item").length;
    var hasThreads = count > 0;
    deleteAllBtn.disabled = !hasThreads;
    if (sessionCountEl) {
      sessionCountEl.textContent = String(count);
    }
    var emptyLabel = document.getElementById("orbit-no-threads");
    if (!hasThreads && !emptyLabel) {
      var p = document.createElement("p");
      p.id = "orbit-no-threads";
      p.className = "orbit-empty-threads";
      p.textContent = "No saved sessions yet. Start a conversation below.";
      threadList.appendChild(p);
    } else if (hasThreads && emptyLabel) {
      emptyLabel.remove();
    }
  }

  function renderEmptyChatState(subtitle) {
    var arrow = window.PATHMATE.svgIcon("arrow-right", 14);
    messagesEl.innerHTML =
      '<div class="orbit-empty-state" id="orbit-welcome-msg">' +
      '<div class="orbit-empty-icon">' + window.PATHMATE.svgIcon("orbit", 24) + "</div>" +
      '<h2 class="orbit-empty-title">How can Orbit AI help your path today?</h2>' +
      '<p class="orbit-empty-desc">' +
      window.PATHMATE.escapeHtml(subtitle || "Ask about skills, career roadmaps, diploma vs degree options, scholarships, or interview preparation.") +
      "</p>" +
      '<div class="orbit-starter-grid">' +
      '<button type="button" class="orbit-starter-card js-orbit-starter" data-prompt="What skills and certifications do I need to become a Cloud Security Engineer?">' +
      '<span class="orbit-starter-title">Cloud Security Roadmap ' + arrow + "</span>" +
      '<span class="orbit-starter-hint">Core skills, certifications, and entry steps</span>' +
      "</button>" +
      '<button type="button" class="orbit-starter-card js-orbit-starter" data-prompt="Compare Polytechnic Diploma vs Intermediate MPC for entering Computer Science engineering.">' +
      '<span class="orbit-starter-title">Diploma vs Intermediate MPC ' + arrow + "</span>" +
      '<span class="orbit-starter-hint">Eligibility, lateral entry, and timeline tradeoffs</span>' +
      "</button>" +
      '<button type="button" class="orbit-starter-card js-orbit-starter" data-prompt="How should a Diploma CSE student prepare for internships and technical interviews?">' +
      '<span class="orbit-starter-title">Internship &amp; Interview Prep ' + arrow + "</span>" +
      '<span class="orbit-starter-hint">Projects, CS fundamentals, and portfolio tips</span>' +
      "</button>" +
      "</div>" +
      "</div>";
  }

  function renderSafeMarkdown(markdownText) {
    var raw = String(markdownText || "").replace(/\r\n?/g, "\n").trim();
    if (!raw) return "";

    var esc = window.PATHMATE.escapeHtml;
    var codeBlocks = [];
    var textWithPlaceholders = raw.replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, function (_, lang, code) {
      var idx = codeBlocks.length;
      var cls = lang ? ' class="language-' + esc(lang) + '"' : "";
      codeBlocks.push("<pre><code" + cls + ">" + esc(code.replace(/\n$/, "")) + "</code></pre>");
      return "\n@@CODE_BLOCK_" + idx + "@@\n";
    });

    function sanitizeHref(url) {
      var trimmed = String(url || "").trim();
      if (/^(https?:\/\/|mailto:)/i.test(trimmed)) {
        return esc(trimmed);
      }
      return null;
    }

    function formatInline(rawInline) {
      var inlineCodes = [];
      var withInlinePlaceholders = String(rawInline || "").replace(/`([^`\n]+)`/g, function (_, code) {
        var idx = inlineCodes.length;
        inlineCodes.push("<code>" + esc(code) + "</code>");
        return "@@INLINE_CODE_" + idx + "@@";
      });

      var inlineLinks = [];
      var withLinkPlaceholders = withInlinePlaceholders.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, function (_, label, url) {
        var href = sanitizeHref(url);
        if (!href) return label;
        var idx = inlineLinks.length;
        inlineLinks.push('<a href="' + href + '" target="_blank" rel="noopener noreferrer">' + esc(label) + "</a>");
        return "@@INLINE_LINK_" + idx + "@@";
      });

      var safe = esc(withLinkPlaceholders);

      safe = safe.replace(/~~([^~\n]+?)~~/g, "<del>$1</del>");
      safe = safe.replace(/\*\*\*([^*\n]+?)\*\*\*/g, "<strong><em>$1</em></strong>");
      safe = safe.replace(/\*\*([^*\n]+?)\*\*/g, "<strong>$1</strong>");
      safe = safe.replace(/__([^_\n]+?)__/g, "<strong>$1</strong>");
      safe = safe.replace(/(^|[^\w*])\*([^*\n]+?)\*(?!\*)/g, "$1<em>$2</em>");
      safe = safe.replace(/(^|[^\w_])_([^_\n]+?)_(?!_)/g, "$1<em>$2</em>");

      safe = safe.replace(/@@INLINE_LINK_(\d+)@@/g, function (_, idx) {
        return inlineLinks[Number(idx)] || "";
      });
      safe = safe.replace(/@@INLINE_CODE_(\d+)@@/g, function (_, idx) {
        return inlineCodes[Number(idx)] || "";
      });
      return safe;
    }

    var lines = textWithPlaceholders.split("\n");
    var htmlParts = [];
    var i = 0;

    function isBlockBoundary(line) {
      var s = line.trim();
      if (!s) return true;
      if (/^@@CODE_BLOCK_\d+@@$/.test(s)) return true;
      if (/^[ \t]{0,4}(#{1,6})\s+/.test(line)) return true;
      if (/^[ \t]*(?:-{3,}|\*{3,}|_{3,})[ \t]*$/.test(line)) return true;
      if (/^[ \t]*>\s?/.test(line)) return true;
      if (/^[ \t]*[-*+]\s+/.test(line)) return true;
      if (/^[ \t]*\d+[.)]\s+/.test(line)) return true;
      if (/^\|.+\|$/.test(s) && i + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1])) return true;
      return false;
    }

    while (i < lines.length) {
      var line = lines[i];
      var trimmed = line.trim();

      if (!trimmed) {
        i += 1;
        continue;
      }

      var blockMatch = trimmed.match(/^@@CODE_BLOCK_(\d+)@@$/);
      if (blockMatch) {
        htmlParts.push(codeBlocks[Number(blockMatch[1])] || "");
        i += 1;
        continue;
      }

      var headingMatch = line.match(/^[ \t]{0,4}(#{1,6})\s+(.+?)\s*#*$/);
      if (headingMatch) {
        var level = Math.min(6, headingMatch[1].length);
        htmlParts.push("<h" + level + ">" + formatInline(headingMatch[2]) + "</h" + level + ">");
        i += 1;
        continue;
      }

      if (/^[ \t]*(?:-{3,}|\*{3,}|_{3,})[ \t]*$/.test(line)) {
        htmlParts.push("<hr>");
        i += 1;
        continue;
      }

      if (/^[ \t]*>\s?/.test(line)) {
        var quoteLines = [];
        while (i < lines.length && /^[ \t]*>\s?/.test(lines[i])) {
          quoteLines.push(lines[i].replace(/^[ \t]*>\s?/, ""));
          i += 1;
        }
        htmlParts.push("<blockquote><p>" + quoteLines.map(formatInline).join("<br>") + "</p></blockquote>");
        continue;
      }

      if (/^\|.+\|$/.test(trimmed) && i + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1])) {
        var parseRow = function (rowStr) {
          return rowStr.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(function (c) {
            return c.trim();
          });
        };
        var headers = parseRow(trimmed);
        i += 2; // skip header and separator
        var bodyRows = [];
        while (i < lines.length && /^\|.+\|$/.test(lines[i].trim())) {
          bodyRows.push(parseRow(lines[i].trim()));
          i += 1;
        }
        var tableHtml = '<div class="md-table-wrap"><table><thead><tr>' +
          headers.map(function (h) { return "<th>" + formatInline(h) + "</th>"; }).join("") +
          "</tr></thead><tbody>" +
          bodyRows.map(function (r) {
            return "<tr>" + headers.map(function (_, idx) { return "<td>" + formatInline(r[idx] || "") + "</td>"; }).join("") + "</tr>";
          }).join("") +
          "</tbody></table></div>";
        htmlParts.push(tableHtml);
        continue;
      }

      if (/^[ \t]*([-*+]|\d+[.)])\s+/.test(line)) {
        var isOrdered = /^[ \t]*\d+[.)]\s+/.test(line);
        var tag = isOrdered ? "ol" : "ul";
        var listItems = [];
        var pattern = isOrdered ? /^[ \t]*\d+[.)]\s+(.+)$/ : /^[ \t]*[-*+]\s+(.+)$/;
        while (i < lines.length && pattern.test(lines[i])) {
          var itemMatch = lines[i].match(pattern);
          listItems.push("<li>" + formatInline(itemMatch[1]) + "</li>");
          i += 1;
        }
        htmlParts.push("<" + tag + ">" + listItems.join("") + "</" + tag + ">");
        continue;
      }

      var paraLines = [trimmed];
      i += 1;
      while (i < lines.length && !isBlockBoundary(lines[i])) {
        paraLines.push(lines[i].trim());
        i += 1;
      }
      htmlParts.push("<p>" + paraLines.map(formatInline).join("<br>") + "</p>");
    }

    return htmlParts.join("\n");
  }

  function needsFrontendMarkdownFallback(rawText, sanitizedHtml) {
    if (!sanitizedHtml) return true;
    var text = String(rawText || "");
    if (!text) return false;
    return /(^|\n)\s{2,4}#{1,6}\s+/.test(text) || /(^|\n)\s*#{5,6}\s+/.test(text);
  }

  function setAssistantBubbleContent(bubble, text, sanitizedHtml) {
    if (!bubble) return;
    if (!needsFrontendMarkdownFallback(text, sanitizedHtml)) {
      bubble.innerHTML = sanitizedHtml;
    } else {
      bubble.innerHTML = renderSafeMarkdown(text);
    }
  }

  function appendBubble(role, text, sanitizedHtml) {
    var welcome = document.getElementById("orbit-welcome-msg");
    if (welcome && role === "user") welcome.remove();

    var bubble = document.createElement(role === "assistant" ? "article" : "div");
    if (role === "assistant") {
      bubble.className = "chat-bubble chat-bubble--assistant markdown-body";
      setAssistantBubbleContent(bubble, text, sanitizedHtml);
    } else {
      bubble.className = "chat-bubble chat-bubble--user";
      bubble.textContent = text;
    }

    messagesEl.appendChild(bubble);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return bubble;
  }

  window.PATHMATE_ORBIT = {
    renderSafeMarkdown: renderSafeMarkdown,
    setAssistantBubbleContent: setAssistantBubbleContent,
  };

  messagesEl.querySelectorAll("article.chat-bubble--assistant[data-raw-markdown]").forEach(function (bubble) {
    var rawMd = bubble.getAttribute("data-raw-markdown") || "";
    if (needsFrontendMarkdownFallback(rawMd, bubble.innerHTML)) {
      bubble.innerHTML = renderSafeMarkdown(rawMd);
    }
  });

  if (messagesEl.querySelector(".chat-bubble")) {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function upsertSidebarThread(id, title) {
    if (!threadList || !id) return;
    var emptyLabel = document.getElementById("orbit-no-threads");
    if (emptyLabel) emptyLabel.remove();

    var existing = threadList.querySelector('.orbit-thread-item[data-conv-id="' + id + '"]');
    if (existing) {
      var titleSpan = existing.querySelector(".orbit-thread-title");
      if (titleSpan) titleSpan.textContent = title;
      syncDeleteAllState();
      return;
    }

    var esc = window.PATHMATE.escapeHtml;
    var item = document.createElement("div");
    item.className = "orbit-thread-item is-active";
    item.setAttribute("data-conv-id", String(id));
    item.innerHTML =
      '<button type="button" class="orbit-thread-btn" data-conv-id="' + id + '" data-load-url="/api/orbit-ai/conversations/' + id + '" title="' + esc(title) + '">' +
      '<span class="orbit-thread-title">' + esc(title) + "</span>" +
      "</button>" +
      '<button type="button" class="orbit-thread-delete" data-conv-id="' + id + '" data-delete-url="/api/orbit-ai/conversations/' + id + '" aria-label="Delete conversation ' + esc(title) + '" title="Delete conversation">' +
      '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>' +
      "</button>";
    threadList.prepend(item);
    syncDeleteAllState();
  }

  async function loadConversation(convId) {
    lastFailedRequest = null;
    hideError();
    messagesEl.innerHTML =
      '<div class="pm-orbit-skeleton" aria-hidden="true">' +
      '<div class="pm-skeleton pm-skeleton--line" style="width:45%;margin-left:auto;"></div>' +
      '<div class="pm-skeleton pm-skeleton--title" style="width:72%;"></div>' +
      '<div class="pm-skeleton pm-skeleton--line" style="width:88%;"></div>' +
      '<div class="pm-skeleton pm-skeleton--line" style="width:64%;"></div>' +
      "</div>";
    var res = await window.PATHMATE.apiFetch("/api/orbit-ai/conversations/" + convId);
    messagesEl.innerHTML = "";
    var msgs = res.messages || [];
    if (!msgs.length) {
      renderEmptyChatState("This session has no messages yet. Ask a career or education question below.");
    } else {
      msgs.forEach(function (m) {
        appendBubble(m.role, m.content, m.content_html);
      });
    }
    setActiveConvId(res.conversation.id, res.conversation.title);
  }

  function setComposerBusy(busy) {
    isSubmitting = Boolean(busy);
    sendBtn.disabled = isSubmitting;
    if (newBtn) newBtn.disabled = isSubmitting;
    if (clearBtn) clearBtn.disabled = isSubmitting;
    messagesEl.querySelectorAll(".js-orbit-starter").forEach(function (btn) {
      btn.disabled = isSubmitting;
    });
  }

  async function consumeSseStream(streamUrl, prompt, targetConvId, loadingBubble) {
    var meta = document.querySelector('meta[name="csrf-token"]');
    var csrfToken = meta ? meta.getAttribute("content") : "";
    var response = await fetch(streamUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        "X-CSRFToken": csrfToken,
      },
      body: JSON.stringify({
        prompt: prompt,
        conversation_id: targetConvId,
      }),
    });

    var contentType = response.headers.get("Content-Type") || "";
    if (!response.ok && contentType.indexOf("text/event-stream") === -1) {
      var errJson = null;
      try {
        errJson = await response.json();
      } catch (e) {
        errJson = { ok: false, error: "Request failed." };
      }
      var err = new Error((errJson && errJson.error) || "Request failed.");
      err.status = response.status;
      err.payload = errJson;
      throw err;
    }

    if (!response.body || typeof response.body.getReader !== "function") {
      return null;
    }

    var reader = response.body.getReader();
    var decoder = new TextDecoder("utf-8");
    var buffer = "";
    var accumulated = "";
    var streamBubble = null;
    var finalPayload = null;
    var rafPending = 0;

    function flushStreamRender() {
      rafPending = 0;
      if (!streamBubble || !accumulated) return;
      streamBubble.innerHTML = renderSafeMarkdown(accumulated);
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function scheduleStreamRender() {
      if (rafPending) return;
      if (typeof window.requestAnimationFrame === "function") {
        rafPending = window.requestAnimationFrame(flushStreamRender);
      } else {
        flushStreamRender();
      }
    }

    function markIncompleteNote(bubble, text) {
      if (!bubble) return;
      var note = document.createElement("p");
      note.className = "orbit-incomplete-note";
      note.textContent = text;
      bubble.appendChild(note);
    }

    function processBlock(block) {
      var eventName = "message";
      var dataLines = [];
      block.split(/\r?\n/).forEach(function (line) {
        if (line.indexOf("event:") === 0) {
          eventName = line.slice(6).trim();
        } else if (line.indexOf("data:") === 0) {
          dataLines.push(line.slice(5).trim());
        }
      });
      if (!dataLines.length) return;
      var payload = JSON.parse(dataLines.join("\n"));

      if (eventName === "chunk") {
        if (loadingBubble && loadingBubble.parentNode) loadingBubble.remove();
        if (!streamBubble) {
          streamBubble = appendBubble("assistant", "", "");
        }
        accumulated += payload.delta || "";
        scheduleStreamRender();
      } else if (eventName === "done") {
        if (rafPending && typeof window.cancelAnimationFrame === "function") {
          window.cancelAnimationFrame(rafPending);
          rafPending = 0;
        }
        if (loadingBubble && loadingBubble.parentNode) loadingBubble.remove();
        if (!streamBubble) {
          streamBubble = appendBubble("assistant", payload.reply, payload.reply_html);
        } else {
          setAssistantBubbleContent(streamBubble, payload.reply, payload.reply_html);
        }
        if (payload.incomplete) {
          markIncompleteNote(
            streamBubble,
            "Note: This response hit the output length limit. Ask Orbit AI to continue if you want the remaining details."
          );
        }
        messagesEl.scrollTop = messagesEl.scrollHeight;
        finalPayload = payload;
      } else if (eventName === "error") {
        if (rafPending && typeof window.cancelAnimationFrame === "function") {
          window.cancelAnimationFrame(rafPending);
          rafPending = 0;
        }
        if (loadingBubble && loadingBubble.parentNode) loadingBubble.remove();
        if (streamBubble && streamBubble.parentNode) {
          if (payload.incomplete && accumulated) {
            streamBubble.innerHTML = renderSafeMarkdown(accumulated);
            markIncompleteNote(streamBubble, "Response interrupted before completion.");
          } else {
            streamBubble.remove();
          }
        }
        var streamErr = new Error(payload.error || "Orbit AI error.");
        streamErr.status = payload.status || 502;
        streamErr.payload = payload;
        throw streamErr;
      }
    }

    while (true) {
      var step = await reader.read();
      if (step.done) break;
      buffer += decoder.decode(step.value, { stream: true });
      var parts = buffer.split(/\r?\n\r?\n/);
      buffer = parts.pop() || "";
      for (var p = 0; p < parts.length; p += 1) {
        if (parts[p].trim()) processBlock(parts[p]);
      }
    }
    if (buffer.trim()) {
      processBlock(buffer);
    }
    return finalPayload;
  }

  async function submitPrompt(promptText, opts) {
    if (isSubmitting) return;
    var options = opts || {};
    var prompt = (promptText || "").trim();
    if (!prompt) return;

    hideError();
    lastFailedRequest = null;

    var userBubble = options.reuseUserBubble || appendBubble("user", prompt);
    var targetConvId = options.convId !== undefined ? options.convId : getActiveConvId();
    if (!options.reuseUserBubble) {
      input.value = "";
      autoResizeInput();
    }
    setComposerBusy(true);

    var loadingBubble = document.createElement("div");
    loadingBubble.className = "chat-bubble chat-bubble--assistant orbit-loading-bubble";
    loadingBubble.innerHTML =
      '<span class="orbit-typing-dots" aria-hidden="true"><span></span><span></span><span></span></span>' +
      "<span>Orbit AI is thinking...</span>";
    messagesEl.appendChild(loadingBubble);
    messagesEl.scrollTop = messagesEl.scrollHeight;

    try {
      var streamUrl = form.getAttribute("data-stream-url");
      var res = null;
      if (streamUrl && window.ReadableStream && window.TextDecoder) {
        res = await consumeSseStream(streamUrl, prompt, targetConvId, loadingBubble);
      }
      if (!res) {
        res = await window.PATHMATE.apiFetch(form.getAttribute("data-send-url"), {
          method: "POST",
          body: JSON.stringify({
            prompt: prompt,
            conversation_id: targetConvId,
          }),
        });
        loadingBubble.remove();
        var fallbackBubble = appendBubble("assistant", res.reply, res.reply_html);
        if (res.incomplete && fallbackBubble) {
          var note = document.createElement("p");
          note.className = "orbit-incomplete-note";
          note.textContent = "Note: This response hit the output length limit. Ask Orbit AI to continue if you want more detail.";
          fallbackBubble.appendChild(note);
        }
      }
      upsertSidebarThread(res.conversation_id, res.title);
      setActiveConvId(res.conversation_id, res.title);
    } catch (err) {
      if (loadingBubble && loadingBubble.parentNode) loadingBubble.remove();
      var payload = (err && err.payload) || {};
      var isNetworkOrTransient =
        typeof payload.retryable === "boolean"
          ? payload.retryable
          : !err.status || err.status >= 500;
      lastFailedRequest = {
        prompt: prompt,
        convId: targetConvId,
        userBubble: userBubble,
      };
      var msg =
        (err && err.message) ||
        "Unable to connect to Orbit AI. Please check your connection and try again.";
      showError(msg, isNetworkOrTransient);
    } finally {
      setComposerBusy(false);
      input.focus();
    }
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    submitPrompt(input.value);
  });

  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  messagesEl.addEventListener("click", function (e) {
    var starter = e.target.closest(".js-orbit-starter");
    if (starter) {
      submitPrompt(starter.getAttribute("data-prompt"));
    }
  });

  if (sidebarToggle && sidebar) {
    sidebarToggle.addEventListener("click", function () {
      var open = sidebar.classList.toggle("is-mobile-open");
      sidebarToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && sidebar.classList.contains("is-mobile-open")) {
        sidebar.classList.remove("is-mobile-open");
        sidebarToggle.setAttribute("aria-expanded", "false");
        sidebarToggle.focus();
      }
    });
  }

  if (threadList) {
    threadList.addEventListener("click", async function (e) {
      var delBtn = e.target.closest(".orbit-thread-delete");
      if (delBtn) {
        var delId = Number(delBtn.getAttribute("data-conv-id"));
        var delUrl = delBtn.getAttribute("data-delete-url");
        askConfirm(
          "Delete Conversation",
          "Delete this conversation and all its messages permanently?",
          "Delete",
          async function () {
            try {
              var res = await window.PATHMATE.apiFetch(delUrl, { method: "DELETE" });
              var row = threadList.querySelector('.orbit-thread-item[data-conv-id="' + delId + '"]');
              if (row) row.remove();
              syncDeleteAllState();

              if (getActiveConvId() === delId) {
                if (res.next_conversation) {
                  await loadConversation(res.next_conversation.id);
                } else {
                  setActiveConvId(null, "New Career Session");
                  renderEmptyChatState();
                }
              }
              window.PATHMATE.showToast("Conversation deleted.", "info");
            } catch (err) {
              window.PATHMATE.showToast(err.message || "Could not delete conversation.", "error");
            }
          }
        );
        return;
      }

      var btn = e.target.closest(".orbit-thread-btn");
      if (!btn) return;
      try {
        await loadConversation(Number(btn.getAttribute("data-conv-id")));
        if (sidebar && sidebar.classList.contains("is-mobile-open")) {
          sidebar.classList.remove("is-mobile-open");
          if (sidebarToggle) sidebarToggle.setAttribute("aria-expanded", "false");
        }
      } catch (err) {
        window.PATHMATE.showToast(err.message || "Could not load conversation.", "error");
      }
    });
  }

  if (newBtn) {
    newBtn.addEventListener("click", async function () {
      if (isSubmitting) return;
      try {
        var res = await window.PATHMATE.apiFetch(newBtn.getAttribute("data-new-url"), {
          method: "POST",
        });
        lastFailedRequest = null;
        hideError();
        var conv = res.conversation;
        renderEmptyChatState("New session started. Ask about career paths, study plans, certifications, colleges, or scholarships.");
        upsertSidebarThread(conv.id, conv.title);
        setActiveConvId(conv.id, conv.title);
      } catch (err) {
        window.PATHMATE.showToast(err.message || "Could not start new session.", "error");
      }
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      var convId = getActiveConvId();
      if (!convId) {
        renderEmptyChatState();
        return;
      }
      askConfirm(
        "Clear Conversation",
        "Clear all messages from the current conversation?",
        "Clear Chat",
        async function () {
          try {
            await window.PATHMATE.apiFetch(clearBtn.getAttribute("data-clear-url"), {
              method: "POST",
              body: JSON.stringify({ conversation_id: convId }),
            });
            upsertSidebarThread(convId, "New Career Session");
            setActiveConvId(convId, "New Career Session");
            renderEmptyChatState("Conversation cleared. How can I help with your career or education goals?");
            window.PATHMATE.showToast("Conversation cleared.", "info");
          } catch (err) {
            window.PATHMATE.showToast(err.message || "Could not clear conversation.", "error");
          }
        }
      );
    });
  }

  if (deleteAllBtn) {
    deleteAllBtn.addEventListener("click", function () {
      askConfirm(
        "Delete All Conversations",
        "Permanently delete all of your Orbit AI conversations and messages?",
        "Delete All",
        async function () {
          try {
            await window.PATHMATE.apiFetch(deleteAllBtn.getAttribute("data-delete-all-url"), {
              method: "DELETE",
            });
            threadList.innerHTML = "";
            syncDeleteAllState();
            setActiveConvId(null, "New Career Session");
            renderEmptyChatState();
            window.PATHMATE.showToast("All conversations deleted.", "info");
          } catch (err) {
            window.PATHMATE.showToast(err.message || "Could not delete conversations.", "error");
          }
        }
      );
    });
  }
});
