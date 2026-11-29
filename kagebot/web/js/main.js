// KageBot arayüzü · giriş noktası
// Modüller:  core/ (durum, API, olay yolu)  ·  views/ (ekranlar)  ·  post/ (kart + editör)
//            ui/ (başlık, gezinme, bildirim)  ·  fx/ (parçacık motoru, efektler)
import {api} from "./core/api.js";
import {on} from "./core/bus.js";
import {$, esc} from "./core/dom.js";
import {SKULL} from "./core/format.js";
import {S, prefs} from "./core/store.js";
import {initSpotlight} from "./fx/effects.js";
import {createGrid} from "./fx/grid.js";
import {KageParticles} from "./fx/particles.js";
import {initEditor} from "./post/editor.js";
import {initHeader, loadQueueCount, loadTicker} from "./ui/header.js";
import {initNavigation, registerLoaders, setUI} from "./ui/navigation.js";
import {initHelp, loadHelp} from "./views/help.js";
import {initNews, loadNews} from "./views/news.js";
import {currentLogoSrc, initSettings, loadSettings} from "./views/settings.js";
import {initSources, loadSources} from "./views/sources.js";

// Komuta görünümündeki küçük ASCII kuru kafa
$("#skull").innerHTML = SKULL.map(l => "<div>" + esc(l).replace(/@@@@/g, '<span class="eye">████</span>') + "</div>").join("");

const grid = createGrid($("#fxGrid"));
KageParticles.init($("#pstage"), $("#pcanvas"), currentLogoSrc());
$("#pfallback").src = currentLogoSrc();

// efektler yalnızca Karanlık görünümünde çalışır (diğerlerinde işlemci boşta kalsın)
on("ui:changed", ui => {
  if (ui === "karanlik") { grid.start(); KageParticles.start(); }
  else { grid.stop(); KageParticles.stop(); }
});

// veri değiştiğinde ilgili her şey yenilenir
const refreshAll = () => { if (!$("#newsView").hidden) loadNews(); loadTicker(); loadQueueCount(); };
on("data:changed", refreshAll);
on("refresh:done", refreshAll);

registerLoaders({news: loadNews, sources: loadSources, settings: loadSettings, help: loadHelp});
initNavigation();
initNews();
initSources();
initSettings();
initHelp();
initEditor();
initHeader();
initSpotlight();

setUI(S.ui, {save: false});
api("/api/settings").then(s => {
  S.settings = s;
  if (s.ui && s.ui !== S.ui && prefs.get("ui", null) === null) setUI(s.ui, {save: false});
}).catch(() => {});
refreshAll();
