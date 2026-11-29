// KageBot arayüzü · giriş noktası
// Modüller:  core/ (durum, API, olay yolu)  ·  views/ (ekranlar)  ·  post/ (kart + editör)
//            ui/ (başlık, gezinme, bildirim)  ·  fx/ (parçacık motoru, efektler)
import {api} from "./core/api.js";
import {on} from "./core/bus.js";
import {$, esc} from "./core/dom.js";
import {SKULL} from "./core/format.js";
import {S} from "./core/store.js";
import {initSpotlight} from "./fx/effects.js";
import {createGrid} from "./fx/grid.js";
import {KageParticles} from "./fx/particles.js";
import {initEditor} from "./post/editor.js";
import {initHeader, loadQueueCount, loadTicker} from "./ui/header.js";
import {initNavigation, registerLoaders} from "./ui/navigation.js";
import {initUpdate} from "./ui/update.js";
import {initCve, loadCve, loadCveCount} from "./views/cve.js";
import {initHelp, loadHelp} from "./views/help.js";
import {initIntegrations, loadIntegrations} from "./views/integrations.js";
import {initNews, loadNews} from "./views/news.js";
import {currentLogoSrc, initSettings, loadSettings} from "./views/settings.js";
import {initSources, loadSources} from "./views/sources.js";

// Komuta görünümündeki küçük ASCII kuru kafa
$("#skull").innerHTML = SKULL.map(l => "<div>" + esc(l).replace(/@@@@/g, '<span class="eye">████</span>') + "</div>").join("");

const grid = createGrid($("#fxGrid"));
KageParticles.init($("#pstage"), $("#pcanvas"), currentLogoSrc());
$("#pfallback").src = currentLogoSrc();

grid.start();
KageParticles.start();

// veri değiştiğinde ilgili her şey yenilenir
const refreshAll = () => { if (!$("#newsView").hidden) loadNews(); loadTicker(); loadQueueCount(); };
on("data:changed", refreshAll);
on("refresh:done", refreshAll);

registerLoaders({news: loadNews, cve: loadCve, sources: loadSources, integrations: loadIntegrations, settings: loadSettings, help: loadHelp});
initNavigation();
initNews();
initSources();
initCve();
initIntegrations();
initSettings();
initHelp();
initEditor();
initHeader();
initUpdate();
initSpotlight();

api("/api/settings").then(s => { S.settings = s; }).catch(() => {});
refreshAll();
loadCveCount();
setInterval(loadCveCount, 5 * 60 * 1000);
