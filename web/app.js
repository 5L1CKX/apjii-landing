(function () {
  var I18N = {
    en: {
      eyebrow: "Online webinar",
      title: "Digital operations for telecom networks",
      lead: "Join our live webinar and see how nasctech STREAMLINE™ turns network data into everyday efficiency.",
      act1: "View the live webinar",
      act2: "Book a demo",
      act3: "Explore STREAMLINE™",
      aboutTitle: "What the webinar covers",
      p1: "Placeholder: short overview of the topic and the speakers.",
      p2: "Placeholder: what you will see in the live demonstration.",
      p3: "Placeholder: who the webinar is for and how long it lasts.",
      date: "Date and time: to be announced. We will send the invitation to your email.",
      formTitle: "Register for the webinar",
      fName: "Name",
      fEmail: "Email",
      fCompany: "Company",
      fPosition: "Position",
      fPhone: "Phone, with country code",
      fDemo: "I am also interested in a demo",
      fConsent: "I agree that nasctech processes my personal data to send me an invitation to the webinar. Placeholder text, to be approved.",
      eName: "Please enter your name.",
      eEmail: "Please enter a valid email address.",
      eConsent: "Consent is required to register.",
      eSend: "Could not send the form. Please try again later.",
      ePhone: "Please enter a valid phone number or leave it empty.",
      eBusy: "Too many registrations from your network right now. Please try again in a few minutes.",
      submit: "Register",
      thanksTitle: "Thank you!",
      thanksText: "You are registered. We will send the invitation to your email.",
      demoNote: "Demo mode: nothing was sent or stored.",
      pageTitle: "Webinar registration | nasctech"
    },
    id: {
      eyebrow: "Webinar online",
      title: "Operasi digital untuk jaringan telekomunikasi",
      lead: "Ikuti webinar langsung kami dan lihat bagaimana nasctech STREAMLINE™ mengubah data jaringan menjadi efisiensi sehari-hari.",
      act1: "Tonton webinar langsung",
      act2: "Jadwalkan demo",
      act3: "Jelajahi STREAMLINE™",
      aboutTitle: "Apa yang dibahas dalam webinar",
      p1: "Contoh teks: ringkasan singkat topik dan para pembicara.",
      p2: "Contoh teks: apa yang akan Anda lihat dalam demo langsung.",
      p3: "Contoh teks: untuk siapa webinar ini dan berapa lama durasinya.",
      date: "Tanggal dan waktu: akan diumumkan. Undangan akan kami kirim ke email Anda.",
      formTitle: "Daftar webinar",
      fName: "Nama",
      fEmail: "Email",
      fCompany: "Perusahaan",
      fPosition: "Jabatan",
      fPhone: "Telepon, dengan kode negara",
      fDemo: "Saya juga tertarik dengan demo",
      fConsent: "Saya setuju nasctech memproses data pribadi saya untuk mengirimkan undangan webinar. Teks contoh, menunggu persetujuan.",
      eName: "Silakan isi nama Anda.",
      eEmail: "Silakan masukkan alamat email yang valid.",
      eConsent: "Persetujuan diperlukan untuk mendaftar.",
      eSend: "Formulir gagal dikirim. Silakan coba lagi nanti.",
      ePhone: "Masukkan nomor telepon yang valid atau kosongkan.",
      eBusy: "Terlalu banyak pendaftaran dari jaringan Anda saat ini. Silakan coba lagi beberapa menit lagi.",
      submit: "Daftar",
      thanksTitle: "Terima kasih!",
      thanksText: "Pendaftaran Anda berhasil. Undangan akan kami kirim ke email Anda.",
      demoNote: "Mode demo: tidak ada data yang dikirim atau disimpan.",
      pageTitle: "Pendaftaran webinar | nasctech"
    }
  };

  var EMAIL = /^[A-Za-z0-9.!#$%&'*+\/=?^_`{|}~-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.[A-Za-z]{2,24}$/;
  var PHONE = /^\+?[0-9 ().-]{5,40}$/;
  var form = document.getElementById("reg");
  var thanks = document.getElementById("thanks");
  var formError = document.getElementById("formError");
  var formBusy = document.getElementById("formBusy");
  var mode = (document.querySelector('meta[name="form-mode"]') || {}).content || "live";
  var lang = "en";

  function safeGet(key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  }
  function safeSet(key, value) {
    try { localStorage.setItem(key, value); } catch (e) {}
  }

  function applyLang(next) {
    lang = I18N[next] ? next : "en";
    document.documentElement.lang = lang;
    document.title = I18N[lang].pageTitle;
    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      var text = I18N[lang][el.getAttribute("data-i18n")];
      if (text) el.textContent = text;
    });
    document.querySelectorAll(".lang button").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-lang") === lang));
    });
    document.getElementById("lang").value = lang;
    safeSet("lang", lang);
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    document.getElementById("theme").textContent = theme === "light" ? "☾" : "☀";
    safeSet("theme", theme);
  }

  function detectSource() {
    var param = new URLSearchParams(location.search).get("src");
    if (param) return param.slice(0, 60);
    var parts = location.pathname.split("/").filter(Boolean);
    var last = parts[parts.length - 1];
    if (last && !/\.[a-z0-9]+$/i.test(last) && last !== "apjii-landing") return last.slice(0, 60);
    return "direct";
  }

  function setInvalid(name, bad) {
    var field = form.querySelector('[name="' + name + '"]');
    var holder = field.closest(".field");
    if (holder) holder.classList.toggle("invalid", bad);
    var err = form.querySelector('[data-err="' + name + '"]');
    if (!holder && err) err.classList.toggle("show", bad);
  }

  function validate() {
    var name = form.elements.name.value.trim();
    var email = form.elements.email.value.trim();
    var phone = form.elements.phone.value.trim();
    var consent = form.elements.consent.checked;
    var phoneOk = !phone || (PHONE.test(phone) && phone.replace(/\D/g, "").length >= 6);
    setInvalid("name", !name);
    setInvalid("email", !EMAIL.test(email));
    setInvalid("phone", !phoneOk);
    setInvalid("consent", !consent);
    return !!name && EMAIL.test(email) && phoneOk && consent;
  }

  function payload() {
    var f = form.elements;
    return {
      name: f.name.value.trim(),
      email: f.email.value.trim(),
      company: f.company.value.trim(),
      position: f.position.value.trim(),
      phone: f.phone.value.trim(),
      demo: f.demo.checked,
      consent: f.consent.checked,
      src: f.src.value,
      lang: lang,
      website: f.website.value
    };
  }

  function done() {
    form.hidden = true;
    thanks.hidden = false;
    document.getElementById("demoNote").hidden = mode !== "demo";
    thanks.focus();
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    formError.hidden = true;
    formBusy.hidden = true;
    if (!validate()) return;
    if (mode === "demo") {
      done();
      return;
    }
    var button = form.querySelector(".btn");
    button.disabled = true;
    fetch(form.getAttribute("data-endpoint"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload())
    }).then(function (res) {
      if (res.status === 429) {
        formBusy.hidden = false;
        return;
      }
      if (res.status === 400) {
        return res.json().then(function (data) {
          (data.errors || []).forEach(function (name) {
            if (form.querySelector('[name="' + name + '"]')) setInvalid(name, true);
          });
          if (!(data.errors || []).length) formError.hidden = false;
        });
      }
      if (!res.ok) throw new Error("status " + res.status);
      done();
    }).catch(function () {
      formError.hidden = false;
    }).then(function () {
      button.disabled = false;
    });
  });

  document.querySelectorAll(".lang button").forEach(function (b) {
    b.addEventListener("click", function () { applyLang(b.getAttribute("data-lang")); });
  });
  document.getElementById("theme").addEventListener("click", function () {
    applyTheme(document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light");
  });

  document.getElementById("src").value = detectSource();
  var savedTheme = safeGet("theme");
  var prefersLight = window.matchMedia && matchMedia("(prefers-color-scheme: light)").matches;
  applyTheme(savedTheme || (prefersLight ? "light" : "dark"));
  var saved = safeGet("lang");
  var browser = (navigator.language || "en").slice(0, 2).toLowerCase();
  applyLang(saved || (browser === "id" ? "id" : "en"));
})();
