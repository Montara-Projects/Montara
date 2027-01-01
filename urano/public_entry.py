"""Read-only visitor surface. Never loads the private editor or starts workers."""
from pathlib import Path
from flask import Blueprint, Response, abort, request

PREFIX='/urano/v1/public'
ASSETS={'montara.css':'text/css','mark.svg':'image/svg+xml'}

def public_entry_blueprint(web_root,origin,*,core_login=False,product_enabled=False,email_auth=False):
    root=Path(web_root)
    original=(root/'index.html').read_text(encoding='utf-8')
    # Use the pinned product's actual mode cards and header mark, not another UI.
    start='  <a class="brand" href="#" data-go="home" aria-label="Montara home">'
    end='  <nav class="steps"'
    mode_start='  <section class="screen" id="mode" hidden>'
    mode_end='  <nav id="showNavigation"'
    assert all(original.count(s)==1 for s in (start,end,mode_start,mode_end))
    brand=original[original.index(start):original.index(end)]
    mode=original[original.index(mode_start):original.index(mode_end)].replace('id="mode" hidden','id="mode"',1)
    mode=mode.replace('data-platform="show" disabled','data-platform="show" disabled',1)
    html='''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Montara</title>
<link rel="icon" href="/urano/v1/public/assets/mark.svg"><link rel="stylesheet" href="/urano/v1/public/assets/montara.css">
<link rel="stylesheet" href="/urano/v1/public/assets/guest.css"><script defer src="/urano/v1/public/assets/guest.js"></script></head>
<body><header class="top guest-top">'''+brand+'''
<button type="button" class="btn ghost" id="guestLogin">Log in</button><button type="button" class="btn primary" id="newVideo" data-go="mode">New project</button>
</header><main>'''+mode+'''
<section class="screen" id="footage" hidden><h2><span id="modeLabel"></span> · Add your files</h2>
<p class="lead small" id="taskHelp"></p><div class="boxes" id="guestBoxes">
<div class="box" id="guestVisual"><button type="button" class="drop guest-drop" data-drop="video"><strong id="guestVisualLabel">Drop your videos</strong><span id="guestVisualHint">Every camera of the performance.</span></button></div>
<div class="box"><button type="button" class="drop guest-drop" data-drop="audio"><strong>Drop your audio tracks</strong><span id="audioSub">Choose the music for your edit.</span></button></div></div>
<div class="actions"><button type="button" class="btn ghost" id="guestBack">Back</button></div></section>
</main><dialog id="guestAuth" aria-labelledby="guestAuthHeading"><div class="guest-auth-card">
<button id="guestAuthClose" class="guest-close" aria-label="Close" type="button">×</button>
<h2 id="guestAuthHeading">Make it yours.</h2><p id="guestAuthNote" class="hint">Sign in to add your files and start editing.</p>
<a href="/urano/v1/google/start" class="btn ghost guest-google"><span aria-hidden="true">G</span> Continue with Google</a>
<div class="guest-email-note">Public signup and email registration are coming soon. Beta sign-in is currently invite-only.</div>
<p class="guest-small">Your files stay private. No files are uploaded until you sign in.</p>
</div></dialog></body></html>'''
    if core_login:
        html=html.replace('/urano/v1/google/start','/auth/login',1)
        html=html.replace('</head>','<script defer src="/urano/v1/public/assets/core-projects.js"></script></head>',1)
        html=html.replace('</main>', '''<section class="screen" id="coreProjectPanel" hidden>
<h2>My projects</h2><p class="hint">Plan: <span id="corePlan"></span></p>
<p class="hint">Local integration preview: project management is connected; editing and rendering are not yet connected.</p>
<form id="coreProjectForm"><label for="coreProjectName">Project name</label>
<input id="coreProjectName" maxlength="120" required><button id="coreCreate" class="btn primary" type="submit">Create project</button></form>
<ul id="coreProjectList"></ul><p id="coreStatus" role="status"></p></section></main>''',1)
    if product_enabled:
        html=html.replace('<span id="corePlan"></span>', '<span id="corePlan"></span> <button id="corePlans" class="btn ghost small" type="button">Plans</button>',1)
        html=html.replace('</head>','<link rel="stylesheet" href="/urano/v1/public/assets/pilot.css"><script defer src="/urano/v1/public/assets/plan-cards.js"></script><script defer src="/urano/v1/public/assets/owner-commercial.js"></script></head>',1)
        if not core_login:raise ValueError("Core login required")
        html=html.replace('<body>','<body data-core-product="true">',1)
        html=html.replace('Local integration preview: project management is connected; editing and rendering are not yet connected.',
            'Local product preview. Select a project, then choose Push, Stage or Mix a song.',1)
        html=html.replace('<ul id="coreProjectList"></ul>','''<ul id="coreProjectList"></ul>
<div id="coreRenderPanel" hidden><h3>Selected project: <span id="coreSelectedProject"></span></h3>
<ul id="coreSourceList"></ul>
<details id="coreMixControls" hidden><summary>Mixer faders</summary><div id="coreFaders"></div></details>
<details id="coreCaptionControls"><summary>Captions</summary>
<label>Style <select id="coreCaptionStyle"><option value="clean_bottom">Clean bottom</option><option value="bold_pop">Bold pop</option><option value="hard_shadow">Hard shadow</option><option value="neon_glow">Neon glow</option><option value="lyric_serif">Lyric serif</option></select></label>
<div id="coreCaptionCues"></div>
<button id="coreCaptionAdd" class="btn ghost small" type="button">Add caption</button>
<p class="hint">Times are relative to the selected edit. Watch the rendered video to check the actual captions.</p></details>
<label>Audio start (seconds) <input id="coreStart" type="number" min="0" value="0" step=".001"></label>
<label>Duration (seconds) <input id="coreDuration" type="number" min="1" max="1800" value="30"></label>
<label>Format <select id="coreAspect"><option value="9:16">Vertical</option><option value="16:9">Horizontal</option></select></label>
<label>Export <select id="coreQuality"><option value="400">400p</option><option value="1080">1080p</option><option value="2160">4K</option></select></label>
<button id="coreRender" class="btn primary" type="button">Continue</button>
<a id="coreDownload" class="btn ghost" hidden>Download</a>
<video id="coreResultVideo" controls playsinline preload="metadata" hidden style="max-width:100%;max-height:65vh"></video>
<audio id="coreResultAudio" controls preload="metadata" hidden></audio>
<p id="coreJobStatus" role="status"></p>
<section id="coreFrames" class="screen" hidden><h2>Pick the frames</h2>
<div id="coreFrameList" class="grid"></div><div class="actions sticky"><button id="coreRenderEdits" class="btn primary" type="button">Render video</button></div></section></div>''',1)
    if email_auth:
        if not core_login:
            raise ValueError("Core login required for email authentication")

        auth_html = Path(__file__).with_name(
            "public_entry_auth.html"
        ).read_text(encoding="utf-8")

        notice = "Public signup and email registration are coming soon. Beta sign-in is currently invite-only."

        marker = (
            '<div class="guest-email-note">'
            + notice
            + '</div>'
        )

        if html.count(marker) != 1:
            raise ValueError(
                "public email marker missing or duplicated"
            )

        html = html.replace(marker, auth_html, 1)

        html = html.replace(
            "</head>",
            '<link rel="stylesheet" href="/urano/v1/public/assets/auth.css"></head>',
            1,
        )

        html = html.replace(
            "</body>",
            '<script defer src="/urano/v1/public/assets/auth.js"></script></body>',
            1,
        )

    bp=Blueprint('jm_public_entry',__name__,url_prefix=PREFIX)
    @bp.before_request
    def expected_host():
        if request.host_url.rstrip('/')!=origin:abort(403)
    def safe(body,mime):
        r=Response(body,mimetype=mime)
        r.headers['Cache-Control']='no-store'
        r.headers['X-Content-Type-Options']='nosniff'
        r.headers['Referrer-Policy']='no-referrer'
        r.headers['X-Frame-Options']='DENY'
        r.headers['Content-Security-Policy']="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        if core_login:r.headers['Content-Security-Policy']+="; connect-src 'self'"
        if product_enabled:r.headers['Content-Security-Policy']+="; media-src 'self'"
        return r
    @bp.get('/')
    def entry():return safe(html,'text/html')
    @bp.get('/assets/<name>')
    def asset(name):
        if email_auth and name in ("auth.js", "auth.css"):
            return safe(
                Path(__file__).with_name(
                    "public_entry_" + name
                ).read_bytes(),
                "text/css" if name.endswith(".css")
                else "application/javascript",
            )
        if name in ASSETS:return safe((root/name).read_bytes(),ASSETS[name])
        if core_login and name=='core-projects.js':return safe(Path(__file__).with_name('modular_core_projects.js').read_bytes(),'application/javascript')
        if product_enabled and name in ('pilot.css','plan-cards.js','owner-commercial.js'):
            return safe((Path(__file__).resolve().parents[1]/'tools'/'commercial-pilot'/name).read_bytes(),'text/css' if name.endswith('.css') else 'application/javascript')
        if name in ('guest.css','guest.js'):
            return safe(Path(__file__).with_name('public_entry_'+name).read_bytes(),'text/css' if name.endswith('.css') else 'application/javascript')
        abort(404)
    return bp
