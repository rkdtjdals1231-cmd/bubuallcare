(function () {
  'use strict';

  /* Mobile navigation */
  var nav = document.getElementById('nav');
  var toggle = document.getElementById('navToggle');
  if (nav && toggle) {
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('is-open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? '메뉴 닫기' : '메뉴 열기');
    });
    nav.addEventListener('click', function (e) {
      if (e.target.tagName === 'A' && nav.classList.contains('is-open')) {
        nav.classList.remove('is-open');
        toggle.setAttribute('aria-expanded', 'false');
      }
    });
  }

  /* Header shadow on scroll */
  var header = document.querySelector('.site-header');
  function onScroll() {
    if (!header) return;
    if (window.scrollY > 12) header.classList.add('is-scrolled');
    else header.classList.remove('is-scrolled');
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  /* Lightbox */
  var lightbox = document.getElementById('lightbox');
  var lightboxImage = document.getElementById('lightboxImage');
  var lightboxCaption = document.getElementById('lightboxCaption');
  var lightboxCount = document.getElementById('lightboxCount');
  var closeBtn = document.getElementById('lightboxClose');
  var prevBtn = document.getElementById('lightboxPrev');
  var nextBtn = document.getElementById('lightboxNext');
  var lbItems = [];
  var lbIndex = 0;

  /* 같은 묶음(시공사례 갤러리 · 자격증 · 안내 포스터 · 후기 카드) 안에서만 좌우로 넘긴다 */
  var LB_GROUP = '.gallery, .cert-deck, .poster-grid, .poster-pair, .rv-card';
  function lbGroup(el) {
    if (!el || !el.closest) return null;
    var host = el.closest(LB_GROUP);
    if (!host) return null;
    var list = [];
    Array.prototype.forEach.call(host.querySelectorAll('[data-full]'), function (b) {
      if (b.closest('.rv-photo.is-extra')) return;
      var img = b.querySelector('img');
      list.push({ src: b.getAttribute('data-full'), alt: img ? img.alt : '' });
    });
    return list.length ? list : null;
  }

  function lbShow(i) {
    if (!lbItems.length) return;
    lbIndex = (i + lbItems.length) % lbItems.length;
    var item = lbItems[lbIndex];
    lightboxImage.src = item.src;
    lightboxImage.alt = item.alt || '';
    if (lightboxCaption) lightboxCaption.textContent = item.alt || '';
    if (lightboxCount) lightboxCount.textContent = lbItems.length > 1 ? (lbIndex + 1) + ' / ' + lbItems.length : '';
    var multi = lbItems.length > 1;
    if (prevBtn) prevBtn.hidden = !multi;
    if (nextBtn) nextBtn.hidden = !multi;
  }

  function openLightbox(src, alt, group) {
    if (!lightbox || !lightboxImage) return;
    lbItems = (group && group.length) ? group.slice() : [{ src: src, alt: alt }];
    var start = lbIndex = 0;
    for (var i = 0; i < lbItems.length; i++) {
      if (lbItems[i].src === src) { start = i; break; }
    }
    if (lbItems.length > 1 && lbItems[start].src !== src) {
      lbItems = [{ src: src, alt: alt }];
      start = 0;
    }
    lbShow(start);
    lightbox.hidden = false;
    document.body.style.overflow = 'hidden';
    if (closeBtn) closeBtn.focus();
  }

  function lbStep(n) {
    if (lbItems.length < 2) return;
    lbShow(lbIndex + n);
  }

  function closeLightbox() {
    if (!lightbox) return;
    lightbox.hidden = true;
    lightboxImage.src = '';
    document.body.style.overflow = '';
  }

  document.querySelectorAll('.shot-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var img = btn.querySelector('img');
      openLightbox(btn.getAttribute('data-full'), img ? img.alt : '', lbGroup(btn));
    });
  });
  if (closeBtn) closeBtn.addEventListener('click', closeLightbox);
  if (prevBtn) prevBtn.addEventListener('click', function () { lbStep(-1); });
  if (nextBtn) nextBtn.addEventListener('click', function () { lbStep(1); });
  if (lightbox) {
    lightbox.addEventListener('click', function (e) {
      if (e.target === lightbox) closeLightbox();
    });

    /* 휴대폰 좌우 스와이프로 이전·다음 사진 */
    var lbTouchX = null;
    lightbox.addEventListener('touchstart', function (e) {
      lbTouchX = e.touches.length === 1 ? e.touches[0].clientX : null;
    }, { passive: true });
    lightbox.addEventListener('touchend', function (e) {
      if (lbTouchX === null) return;
      var t = e.changedTouches && e.changedTouches[0];
      if (t) {
        var dx = t.clientX - lbTouchX;
        if (Math.abs(dx) > 45) lbStep(dx < 0 ? 1 : -1);
      }
      lbTouchX = null;
    }, { passive: true });
  }
  document.addEventListener('keydown', function (e) {
    if (!lightbox || lightbox.hidden) return;
    if (e.key === 'Escape') closeLightbox();
    else if (e.key === 'ArrowLeft') { e.preventDefault(); lbStep(-1); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); lbStep(1); }
  });

  /* ---------- 시공 사례 더보기 (PC: 처음 6장 → 12장씩 펼치기) ---------- */
  var casesGallery = document.getElementById('casesGallery');
  var casesMore = document.getElementById('casesMore');
  if (casesGallery && casesMore) {
    var caseShots = Array.prototype.slice.call(casesGallery.querySelectorAll('.shot'));
    var caseTotal = caseShots.length;
    var caseInitial = Math.min(parseInt(casesMore.getAttribute('data-initial'), 10) || 6, caseTotal);
    var caseStep = parseInt(casesMore.getAttribute('data-step'), 10) || 12;
    var caseLabel = casesMore.querySelector('.gallery-more-label');
    var caseCount = casesMore.querySelector('.gallery-more-count');
    var caseShown = caseInitial;

    function casePaint(prevShown) {
      for (var i = 0; i < caseTotal; i++) {
        var on = i < caseShown;
        caseShots[i].classList.toggle('is-shown', on);
        if (on && i >= prevShown) caseShots[i].classList.add('is-in');
      }
      var all = caseShown >= caseTotal;
      if (caseLabel) caseLabel.textContent = all ? '접기' : '시공사례 더보기';
      if (caseCount) {
        caseCount.textContent = all
          ? '(' + caseInitial + '개만 보기)'
          : '(' + caseShown + ' / ' + caseTotal + ')';
      }
      casesMore.setAttribute('aria-expanded', caseShown > caseInitial ? 'true' : 'false');
    }

    casePaint(caseShown);

    casesMore.addEventListener('click', function () {
      var prev = caseShown;
      if (caseShown >= caseTotal) {
        /* 다 펼친 뒤 한 번 더 누르면 처음 6장만 남기고 접고, 갤러리 시작점으로 만든다 */
        caseShown = caseInitial;
        casePaint(caseTotal);
        var top = casesGallery.getBoundingClientRect().top + window.pageYOffset - 86;
        window.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
      } else {
        caseShown = Math.min(caseShown + caseStep, caseTotal);
        casePaint(prev);
      }
    });
  }

  /* Reveal on scroll */
  var revealTargets = document.querySelectorAll(
    '.section-head, .card, .service-card, .poster, .shot, .cert, .area-card, .area-tags, .cert-facts, .store-photo'
  );
  if ('IntersectionObserver' in window) {
    revealTargets.forEach(function (el) { el.classList.add('reveal'); });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-in');
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    revealTargets.forEach(function (el) { io.observe(el); });
  }

  /* ---------- 설치 안내 탭 포스터 ---------- */
  var guide = document.getElementById('guide');
  if (guide) {
    var gTabs = Array.prototype.slice.call(guide.querySelectorAll('.guide-tab'));
    var gPanels = Array.prototype.slice.call(guide.querySelectorAll('.guide-panel'));

    function gActivate(tab) {
      if (!tab) return;
      var target = tab.getAttribute('data-panel');
      gTabs.forEach(function (t) {
        var on = t === tab;
        t.classList.toggle('is-active', on);
        t.setAttribute('aria-selected', on ? 'true' : 'false');
        t.setAttribute('tabindex', on ? '0' : '-1');
      });
      gPanels.forEach(function (p) {
        var on = p.id === target;
        p.classList.toggle('is-active', on);
        if (on) {
          Array.prototype.forEach.call(p.querySelectorAll('.reveal'), function (el) {
            el.classList.add('is-in');
          });
        }
      });
    }

    guide.classList.add('is-ready');

    gTabs.forEach(function (tab, i) {
      tab.setAttribute('tabindex', tab.classList.contains('is-active') ? '0' : '-1');
      tab.addEventListener('click', function () { gActivate(tab); });
      tab.addEventListener('keydown', function (e) {
        var next = null;
        if (e.key === 'ArrowRight') next = gTabs[(i + 1) % gTabs.length];
        else if (e.key === 'ArrowLeft') next = gTabs[(i - 1 + gTabs.length) % gTabs.length];
        else if (e.key === 'Home') next = gTabs[0];
        else if (e.key === 'End') next = gTabs[gTabs.length - 1];
        if (next) {
          e.preventDefault();
          next.focus();
          gActivate(next);
        }
      });
    });

    function gFromHash() {
      var h = (location.hash || '').replace('#', '');
      if (!h) return;
      for (var i = 0; i < gTabs.length; i++) {
        if (gTabs[i].id === h) { gActivate(gTabs[i]); return; }
      }
    }
    window.addEventListener('hashchange', gFromHash);
    gFromHash();
  }

  /* ---------- 시공후기 (온라인 플랫폼 후기) ---------- */
  var rvGrid = document.getElementById('rvGrid');
  var rvMoreBtn = document.getElementById('rvMore');
  var rvLoading = document.getElementById('rvLoading');
  var rvTabs = Array.prototype.slice.call(document.querySelectorAll('.rv-tab'));

  if (rvGrid) {
    var RV_STEP = window.matchMedia('(max-width: 560px)').matches ? 4 : 9;
    var rvRoot = [];
    var rvList = [];
    var rvFilter = 'all';
    var rvShown = 0;

    function rvEsc(v) {
      return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
        return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
      });
    }

    /* 후기 작성자명 마스킹: 첫 글자만 남기고 나머지 글자 수만큼 * (예: 대한국인 → 대***) */
    function rvMaskName(v) {
      var s = String(v == null ? '' : v).trim();
      var chars = Array.from(s);
      if (chars.length < 2) return s;
      return chars[0] + new Array(chars.length).join('*');
    }

    function rvStars(n) {
      var v = Math.max(0, Math.min(5, Math.round(Number(n) || 0)));
      return '★★★★★'.slice(0, v) + '☆☆☆☆☆'.slice(0, 5 - v);
    }

    function rvPhotoHtml(r) {
      var photos = r.photos || [];
      if (!photos.length) return '';
      var head = photos.length > 4 ? 3 : photos.length;
      var out = [];
      photos.forEach(function (p, i) {
        out.push(
          '<button class="rv-photo' + (i >= head ? ' is-extra' : '') + '" type="button"' +
          ' data-full="' + rvEsc(p.src) + '"' +
          ' aria-label="' + rvEsc(r.date + ' ' + r.category + ' 시공 후기 사진 ' + (i + 1)) + ' 크게 보기">' +
          '<img src="' + rvEsc(p.src) + '" alt="' + rvEsc(r.category + ' 시공 후기 사진') + '"' +
          ' width="' + (p.w || 800) + '" height="' + (p.h || 800) + '" loading="lazy" decoding="async"></button>'
        );
      });
      if (photos.length > 4) {
        out.push('<button class="rv-photo-more" type="button" aria-label="사진 더 보기">+' + (photos.length - head) + '</button>');
      }
      var cols = photos.length >= 4 ? 4 : (photos.length === 3 ? 3 : 2);
      return '<div class="rv-photos" style="grid-template-columns:repeat(' + cols + ',1fr)">' + out.join('') + '</div>';
    }

    function rvCardHtml(r) {
      var long = (r.body || '').length > 175;
      return '<article class="rv-card">' +
        '<div class="rv-top">' +
          '<span class="rv-cat">' + rvEsc(r.category) + '</span>' +
          '<span class="rv-date">' + rvEsc(r.date) + '</span>' +
        '</div>' +
        '<div class="rv-stars" aria-label="별점 ' + rvEsc(r.rating) + '점">' + rvStars(r.rating) + '</div>' +
        '<div class="rv-meta"><strong>' + rvEsc(rvMaskName(r.author)) + '</strong>' +
          (r.region ? '<span>' + rvEsc(r.region) + '</span>' : '') + '</div>' +
        '<p class="rv-body">' + rvEsc(r.body) + '</p>' +
        (long ? '<button class="rv-toggle" type="button">후기 전문 보기</button>' : '') +
        rvPhotoHtml(r) +
        (r.reply ? '<details class="rv-reply"><summary>사장님 답글</summary><p>' + rvEsc(r.reply) + '</p></details>' : '') +
        '</article>';
    }

    function rvUpdateMore() {
      if (!rvMoreBtn) return;
      var rest = rvList.length - rvShown;
      if (rest > 0) {
        rvMoreBtn.hidden = false;
        rvMoreBtn.textContent = '후기 더보기 (' + rest + '건)';
      } else {
        rvMoreBtn.hidden = true;
      }
    }

    function rvAppend(from, to) {
      var html = '';
      for (var i = from; i < to; i++) html += rvCardHtml(rvList[i]);
      if (html) rvGrid.insertAdjacentHTML('beforeend', html);
      rvShown = to;
      rvUpdateMore();
    }

    function rvRender() {
      rvList = rvFilter === 'all' ? rvRoot : rvRoot.filter(function (r) { return r.category === rvFilter; });
      rvGrid.innerHTML = '';
      if (!rvList.length) {
        rvGrid.innerHTML = '<p class="rv-empty">해당 카테고리의 후기가 아직 없습니다.</p>';
        rvShown = 0;
        rvUpdateMore();
        return;
      }
      rvAppend(0, Math.min(RV_STEP, rvList.length));
    }

    if (rvMoreBtn) {
      rvMoreBtn.addEventListener('click', function () {
        rvAppend(rvShown, Math.min(rvShown + RV_STEP, rvList.length));
      });
    }

    rvTabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        rvTabs.forEach(function (t) {
          t.classList.remove('is-active');
          t.setAttribute('aria-selected', 'false');
        });
        tab.classList.add('is-active');
        tab.setAttribute('aria-selected', 'true');
        rvFilter = tab.getAttribute('data-cat') || 'all';
        rvRender();
      });
    });

    /* 후기 카드 안의 사진 확대 · 사진 더 보기 · 긴 후기 펼치기 */
    rvGrid.addEventListener('click', function (e) {
      var el = e.target;
      if (!el || !el.closest) return;

      var photo = el.closest('.rv-photo');
      if (photo) {
        var img = photo.querySelector('img');
        openLightbox(photo.getAttribute('data-full'), img ? img.alt : '', lbGroup(photo));
        return;
      }

      var moreBtn = el.closest('.rv-photo-more');
      if (moreBtn) {
        var wrap = moreBtn.parentNode;
        Array.prototype.forEach.call(wrap.querySelectorAll('.rv-photo.is-extra'), function (p) {
          p.classList.remove('is-extra');
        });
        moreBtn.remove();
        return;
      }

      var toggle = el.closest('.rv-toggle');
      if (toggle) {
        var card = toggle.closest('.rv-card');
        var body = card ? card.querySelector('.rv-body') : null;
        if (body) body.classList.add('is-open');
        toggle.remove();
      }
    });

    fetch('reviews_data.json?v=20261223-2', { cache: 'no-cache' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        rvRoot = (data.reviews || []).slice().sort(function (a, b) {
          return String(b.sort || b.date).localeCompare(String(a.sort || a.date));
        });
        if (rvLoading) rvLoading.hidden = true;
        rvRender();
      })
      .catch(function () {
        if (rvLoading) {
          rvLoading.hidden = false;
          rvLoading.textContent = '후기를 불러오지 못했습니다. 잠시 후 새로고침해 주세요.';
        }
      });
  }

  /* 온라인 스토어 시리즈 필터 (전체 · 일반형 L11 · 콘덴싱 L20 · 콘덴싱 P10) */
  var storeGrid = document.getElementById('storeGrid');
  var storeTabs = Array.prototype.slice.call(document.querySelectorAll('.store-tab'));
  if (storeGrid && storeTabs.length) {
    var storeCards = Array.prototype.slice.call(storeGrid.querySelectorAll('.store-card'));
    storeTabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        var key = tab.getAttribute('data-series') || 'all';
        storeTabs.forEach(function (t) {
          t.classList.remove('is-active');
          t.setAttribute('aria-selected', 'false');
        });
        tab.classList.add('is-active');
        tab.setAttribute('aria-selected', 'true');
        storeCards.forEach(function (card) {
          var show = key === 'all' || card.getAttribute('data-series') === key;
          card.classList.toggle('is-hidden', !show);
        });
      });
    });
  }

  /* Year */
  var yearEl = document.getElementById('year');
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());
})();
