// LAGO // efeitos visuais do tema Lago para o GNOME Shell (45+).
//
//   janelas    abrem e fecham como um reflexo na água: a imagem ondula e se acalma (na GPU)
//   visão      a visão geral (tecla Super) ondula ao abrir
//   fundo      de vez em quando, vagalumes passam pelo papel de parede e uma ondinha se abre na água
//
// Configuração: ~/.config/arasaka/fx.json  { "windows": true, "overview": true, "background": true }
// O comando lago-fx muda esse arquivo, e a extensão aplica na hora (sem sair da sessão).
// O identificador (arasaka-fx@arasaka.local) é o de sempre, para a atualização cair por cima da versão antiga.

import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const DEFAULTS = {windows: true, overview: true, background: true};
const CONFIG = GLib.build_filenamev([GLib.get_user_config_dir(), 'arasaka', 'fx.json']);
const HOOK = Cogl.SnippetHook ? Cogl.SnippetHook.FRAGMENT : Shell.SnippetHook.FRAGMENT;

// ---------------------------------------------------------------- shader da água
const RIPPLE_DECL = `
  uniform sampler2D uTexture;
  uniform float uAmount;   // 0 = água parada, 1 = onda mais forte
  uniform float uPhase;    // onde a onda está
  uniform float uAspect;   // largura / altura, para a onda sair redonda
`;
const RIPPLE_CODE = `
  vec2 uv = cogl_tex_coord_in[0].st;
  float a = uAmount;
  vec2 d = (uv - 0.5) * vec2(uAspect, 1.0);
  float dist = length(d);
  // anéis que saem do centro, mais um balanço leve de lado, como um reflexo
  float wave = sin(dist * 26.0 - uPhase) * exp(-dist * 1.6);
  vec2 p = uv + (d / max(dist, 0.001)) * wave * 0.013 * a;
  p.x += sin(uv.y * 34.0 + uPhase * 1.3) * 0.0035 * a;
  vec4 c = texture2D(uTexture, clamp(p, 0.001, 0.999)); // na borda da tela não abre fresta
  // a crista da onda pega a luz da lanterna
  c.rgb += vec3(1.0, 0.71, 0.33) * max(wave, 0.0) * 0.14 * a * c.a;
  cogl_color_out = c * cogl_color_in.a;
`;

const RippleEffect = GObject.registerClass({
    Properties: {
        'amount': GObject.ParamSpec.double('amount', '', '', GObject.ParamFlags.READWRITE, 0, 1, 0),
    },
}, class RippleEffect extends Shell.GLSLEffect {
    _init() {
        super._init();
        this.phase = 0;
        this.connect('notify::amount', () => this.queue_repaint());
    }

    vfunc_build_pipeline() {
        this.add_glsl_snippet(HOOK, RIPPLE_DECL, RIPPLE_CODE, false);
    }

    vfunc_paint_target(node, ctx) {
        const actor = this.get_actor();
        const aspect = actor && actor.height > 0 ? actor.width / actor.height : 1;
        this.set_uniform_float(this.get_uniform_location('uTexture'), 1, [0]);
        this.set_uniform_float(this.get_uniform_location('uAmount'), 1, [this.amount]);
        this.set_uniform_float(this.get_uniform_location('uPhase'), 1, [this.phase]);
        this.set_uniform_float(this.get_uniform_location('uAspect'), 1, [aspect]);
        super.vfunc_paint_target(node, ctx);
    }
});

const animations = () => St.Settings.get().enable_animations;

// Onda passageira num ator: começa em "from", vai a "to" em "ms" e sai sozinha
function ripple(actor, {ms = 480, from = 1, to = 0} = {}) {
    if (!actor || actor._lagoRipple || !animations())
        return;
    const fx = new RippleEffect();
    fx.amount = from;
    actor._lagoRipple = fx;
    actor.add_effect_with_name('lago-ripple', fx);
    const tl = new Clutter.Timeline({actor, duration: ms});
    const stop = () => {
        tl.stop();
        if (actor._lagoRipple === fx) {
            delete actor._lagoRipple;
            try {
                actor.remove_effect(fx);
            } catch {
                // o ator já foi destruído
            }
        }
    };
    tl.connect('new-frame', () => {
        const t = tl.get_progress();
        const e = 1 - (1 - t) * (1 - t); // acalma rápido no começo e devagar no fim
        fx.phase = t * 11;
        fx.amount = Math.max(0, Math.min(1, from + (to - from) * e));
    });
    tl.connect('completed', stop);
    actor.connect('destroy', () => tl.stop());
    tl.start();
}

// ---------------------------------------------------------------- fundo: vagalumes e ondinhas
// Uma "visita" dura uns 12 segundos e depois o fundo descansa: assim a tela não fica redesenhando à toa.
const BackgroundFx = GObject.registerClass(class BackgroundFx extends St.Widget {
    _init(monitor, index) {
        super._init({style_class: 'lago-fx-bg', reactive: false, clip_to_allocation: true});
        this.set_position(monitor.x, monitor.y);
        this.set_size(monitor.width, monitor.height);
        this._index = index;
        this._timers = [];
        this._later(2500, () => this._visit());
    }

    _later(ms, fn) {
        const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
            this._timers = this._timers.filter(t => t !== id);
            fn();
            return GLib.SOURCE_REMOVE;
        });
        this._timers.push(id);
    }

    _visit() {
        this._later(28000 + Math.random() * 25000, () => this._visit());
        // em tela cheia (jogo, vídeo) ou com as animações do sistema desligadas, ninguém vem
        if (!animations() || global.display.get_monitor_in_fullscreen(this._index))
            return;
        const n = 5 + Math.floor(Math.random() * 4);
        for (let i = 0; i < n; i++)
            this._later(Math.random() * 3000, () => this._firefly());
        this._later(1500 + Math.random() * 6000, () => this._ring());
    }

    _firefly() {
        const {width: w, height: h} = this;
        const size = Math.round(h * (0.022 + Math.random() * 0.018));
        const f = new St.Widget({
            style_class: 'lago-fx-firefly', reactive: false, width: size, height: size, opacity: 0,
            x: Math.round(Math.random() * w), y: Math.round(h * (0.35 + Math.random() * 0.55)),
        });
        this.add_child(f);
        const ms = 6500 + Math.random() * 2500;
        f.ease({
            translation_x: (Math.random() - 0.5) * w * 0.16,
            translation_y: -h * (0.04 + Math.random() * 0.12),
            duration: ms, mode: Clutter.AnimationMode.EASE_IN_OUT_SINE,
        });
        // pisca devagar: acende, enfraquece, acende e some
        const steps = [235, 70, 220, 0];
        const blink = () => {
            const opacity = steps.shift();
            f.ease_property('opacity', opacity, {
                duration: ms / 4, mode: Clutter.AnimationMode.EASE_IN_OUT_SINE,
                onComplete: () => (steps.length ? blink() : f.destroy()),
            });
        };
        blink();
    }

    _ring() {
        const {width: w, height: h} = this;
        const rw = Math.round(w * 0.12), rh = Math.round(rw * 0.25);
        const x = Math.round(w * (0.08 + Math.random() * 0.75)), y = Math.round(h * (0.68 + Math.random() * 0.22));
        for (let i = 0; i < 3; i++) {
            this._later(i * 520 + 1, () => {
                const r = new St.Widget({style_class: 'lago-fx-ring', reactive: false, width: rw, height: rh, x, y,
                    scale_x: 0.08, scale_y: 0.08, opacity: 190});
                r.set_pivot_point(0.5, 0.5);
                this.add_child(r);
                r.ease({scale_x: 1, scale_y: 1, opacity: 0, duration: 3000, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
                    onComplete: () => r.destroy()});
            });
        }
    }

    vfunc_destroy() {
        for (const id of this._timers)
            GLib.source_remove(id);
        this._timers = [];
        for (const c of this.get_children())
            c.remove_all_transitions();
        super.vfunc_destroy();
    }
});

// ---------------------------------------------------------------- extensão
export default class LagoFx extends Extension {
    enable() {
        this._cfg = this._readConfig();
        this._sig = [];
        this._bg = [];
        this._sig.push([global.window_manager, global.window_manager.connect('map', (_w, actor) => this._onMap(actor))]);
        this._sig.push([global.window_manager, global.window_manager.connect('destroy', (_w, actor) => this._onDestroy(actor))]);
        this._sig.push([Main.overview, Main.overview.connect('showing', () => this._onOverview())]);
        this._sig.push([Main.layoutManager, Main.layoutManager.connect('monitors-changed', () => this._rebuild())]);
        // vigia a pasta (o arquivo pode ainda não existir, e o lago-fx o regrava inteiro)
        const dir = GLib.path_get_dirname(CONFIG);
        GLib.mkdir_with_parents(dir, 0o700);
        this._monitor = Gio.File.new_for_path(dir).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null);
        this._monitor.connect('changed', (_m, file, other) => {
            const names = [file, other].filter(Boolean).map(f => f.get_basename());
            if (!names.includes('fx.json'))
                return;
            const cfg = this._readConfig();
            if (JSON.stringify(cfg) === JSON.stringify(this._cfg))
                return;
            this._cfg = cfg;
            this._rebuild();
        });
        this._rebuild();
        // lanterna no botão do menu do Zorin (as outras extensões podem carregar depois desta)
        this._branded = new Map();
        this._sig.push([Main.extensionManager, Main.extensionManager.connect('extension-state-changed', () => this._brandSoon())]);
        this._brandSoon();
        this._selfTest();
    }

    disable() {
        for (const [obj, id] of this._sig)
            obj.disconnect(id);
        this._sig = [];
        if (this._monitor) {
            this._monitor.cancel();
            this._monitor = null;
        }
        this._clear();
        this._unbrand();
        if (this._brandTimer) {
            GLib.source_remove(this._brandTimer);
            this._brandTimer = 0;
        }
        if (this._testTimer) {
            GLib.source_remove(this._testTimer);
            this._testTimer = 0;
        }
    }

    // ---------------------------------------------------------------- lanterna no botão do menu
    _brandSoon() {
        if (this._brandTimer)
            GLib.source_remove(this._brandTimer);
        let tries = 0;
        this._brandTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1500, () => {
            this._brand();
            tries++;
            if (tries < 8)
                return GLib.SOURCE_CONTINUE; // o painel do Zorin pode ser montado alguns segundos depois
            this._brandTimer = 0;
            return GLib.SOURCE_REMOVE;
        });
    }

    _isZorinLogo(gicon) {
        return gicon instanceof Gio.FileIcon && /zorin-icon-symbolic\.svg$/.test(gicon.get_file().get_path() ?? '');
    }

    _brand() {
        const ours = Gio.FileIcon.new(this.dir.get_child('lago-symbolic.svg'));
        const walk = actor => {
            if (actor instanceof St.Icon && !this._branded.has(actor) && this._isZorinLogo(actor.gicon)) {
                const original = actor.gicon;
                actor.gicon = ours;
                // se o menu do Zorin trocar o ícone de novo (configuração mudou), volta a lanterna
                const id = actor.connect('notify::gicon', () => {
                    if (this._isZorinLogo(actor.gicon))
                        actor.gicon = ours;
                });
                const did = actor.connect('destroy', () => this._branded.delete(actor));
                this._branded.set(actor, {original, ids: [id, did]});
            }
            for (const c of actor.get_children())
                walk(c);
        };
        walk(Main.layoutManager.uiGroup);
    }

    _unbrand() {
        for (const [actor, {original, ids}] of this._branded ?? []) {
            for (const id of ids)
                actor.disconnect(id);
            actor.gicon = original;
        }
        this._branded = new Map();
    }

    _readConfig() {
        try {
            const [, bytes] = GLib.file_get_contents(CONFIG);
            return {...DEFAULTS, ...JSON.parse(new TextDecoder().decode(bytes))};
        } catch {
            return {...DEFAULTS};
        }
    }

    _clear() {
        for (const a of this._bg)
            a.destroy();
        this._bg = [];
    }

    _rebuild() {
        this._clear();
        if (!this._cfg.background)
            return;
        Main.layoutManager.monitors.forEach((m, i) => {
            const bg = new BackgroundFx(m, i);
            Main.layoutManager._backgroundGroup.add_child(bg);
            this._bg.push(bg);
        });
    }

    _wantsWindow(actor) {
        if (!this._cfg.windows || !actor || !actor.meta_window)
            return false;
        const t = actor.meta_window.get_window_type();
        return t === Meta.WindowType.NORMAL || t === Meta.WindowType.DIALOG || t === Meta.WindowType.MODAL_DIALOG;
    }

    _onMap(actor) {
        if (this._wantsWindow(actor) && !actor.meta_window.is_fullscreen())
            ripple(actor, {ms: 520, from: 1, to: 0});
    }

    _onDestroy(actor) {
        if (this._wantsWindow(actor))
            ripple(actor, {ms: 220, from: 0.15, to: 0.9});
    }

    _onOverview() {
        if (this._cfg.overview)
            ripple(Main.layoutManager.overviewGroup, {ms: 520, from: 0.6, to: 0});
    }

    // Teste sem tela (gnome-shell --headless): ARASAKA_FX_SELFTEST=<pasta> tira prints do efeito parado em pontos fixos
    _selfTest() {
        const dir = GLib.getenv('ARASAKA_FX_SELFTEST');
        if (!dir || globalThis._lagoFxTested)
            return;
        globalThis._lagoFxTested = true;
        const shot = async name => {
            const file = Gio.File.new_for_path(`${dir}/${name}.png`);
            const stream = file.replace(null, false, Gio.FileCreateFlags.NONE, null);
            await new Shell.Screenshot().screenshot(false, stream);
            stream.close(null);
        };
        const wait = ms => new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => r() ?? GLib.SOURCE_REMOVE));
        const log = msg => GLib.file_set_contents(`${dir}/log.txt`, `${msg}\n`);
        this._testTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 3000, () => {
            this._testTimer = 0;
            (async () => {
                try {
                    await shot('1-desktop');
                    // onda parada no meio, aplicada na tela inteira
                    const fx = new RippleEffect();
                    fx.amount = 0.9;
                    fx.phase = 4;
                    global.stage.add_effect_with_name('lago-test', fx);
                    await new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 500, () => r() ?? GLib.SOURCE_REMOVE));
                    await shot('2-onda');
                    global.stage.remove_effect(fx);
                    Main.overview.show();
                    await new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => r() ?? GLib.SOURCE_REMOVE));
                    await shot('3-overview');
                    Main.overview.hide();
                    await wait(800);
                    // janela de verdade: print 110 ms depois de aparecer (no meio da onda de abertura)
                    const mapped = new Promise(r => {
                        const id = global.window_manager.connect('map', () => {
                            global.window_manager.disconnect(id);
                            GLib.timeout_add(GLib.PRIORITY_DEFAULT, 110, () => r() ?? GLib.SOURCE_REMOVE);
                        });
                    });
                    GLib.spawn_command_line_async('gnome-calculator');
                    await mapped;
                    await shot('4-window-open');
                    await wait(900);
                    await shot('5-window');
                    // a mesma onda parada na janela (no Shell sem tela a animação passa rápido demais para o print)
                    const win = global.get_window_actors().find(a => a.meta_window.get_window_type() === Meta.WindowType.NORMAL);
                    if (win) {
                        const fx = new RippleEffect();
                        fx.amount = 0.9;
                        fx.phase = 4;
                        win.add_effect_with_name('lago-test', fx);
                        await wait(300);
                        await shot('6-window-onda');
                        win.remove_effect(fx);
                    }
                    // menus do painel, para conferir o CSS do tema
                    for (const [name, area] of [['8-ajustes', 'quickSettings'], ['9-calendario', 'dateMenu']]) {
                        Main.panel.statusArea[area]?.menu.open();
                        await wait(600);
                        await shot(name);
                        Main.panel.statusArea[area]?.menu.close();
                        await wait(300);
                    }
                    // configuração mudada com a sessão rodando (como o comando lago-fx faz)
                    const count = () => `fundo=${Main.layoutManager._backgroundGroup.get_children().filter(a => a instanceof BackgroundFx).length}`;
                    const before = count();
                    const brandedBefore = this._branded.size;
                    await shot('7-taskbar');
                    GLib.mkdir_with_parents(GLib.path_get_dirname(CONFIG), 0o700);
                    GLib.file_set_contents(CONFIG, '{"background": false}');
                    await wait(1500);
                    const afterCfg = count();
                    // bloquear e desbloquear: o GNOME desliga e liga as extensões
                    Main.sessionMode.pushMode('unlock-dialog');
                    await wait(800);
                    const locked = count();
                    Main.sessionMode.popMode('unlock-dialog');
                    await wait(1200);
                    log(`ok | logo no menu: ${brandedBefore} | antes ${before} | config background=false ${afterCfg} | bloqueado ${locked} | desbloqueado ${count()}`);
                } catch (e) {
                    log(`ERRO ${e}\n${e.stack}`);
                }
            })();
            return GLib.SOURCE_REMOVE;
        });
    }
}
