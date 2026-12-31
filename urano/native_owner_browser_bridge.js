/* Native Chema Owner adapter.
 * Runs BEFORE Chema's unmodified scripts. No dashboard, catalog or extra UI.
 * A browser never supplies owner_id, workspace UUID, PID, socket or unit.
 * A verified Google session/CSRF selects the workspace at the Owner server;
 * the root broker repeats the identity check for every worker descriptor.
 * Unknown native APIs are blocked, not accidentally sent to a shared Engine.
 */
(() => {
  'use strict';
  // Enabled by this reviewed private Owner frontend release. Other deployed
  // labs keep their own immutable assets and local pages do not load this bridge.
  window.MONTARA_STAGE_CONTINUOUS_REVIEW = true;
  const originalFetch = window.fetch.bind(window);
  const routes = new Set([
    'api/v1/wizard/projects', 'api/v1/wizard/projects/new',
    'api/v1/wizard/projects/open', 'api/v1/wizard/projects/delete',
    'api/v1/wizard/draft', 'api/v1/wizard/prepare', 'api/v1/wizard/start',
    'api/v1/wizard/cancel', 'api/v1/wizard/heartbeat', 'api/v1/wizard/recover-sync', 'api/v1/wizard/status',
    'api/v1/captions/auto-read', 'api/v1/captions/auto-read/status',
    'api/v1/wizard/compose-base', 'api/v1/wizard/result', 'api/v1/wizard/compose',
    'api/v1/wizard/spherical-source-frame',
    'api/v1/wizard/spherical-preview',
    'api/v1/project', 'montara/recovery/latest',
    'api/v1/artifacts/sync', 'api/v1/stages/sync/anchor', 'api/v1/stages/sync/compare',
    'api/v1/wizard/review', 'api/v1/wizard/review/replace',
    'api/v1/wizard/review/render',
    'api/v1/wizard/upload','montara/uploads','montara/branding','montara/logo',
    'api/v1/edit/shot', 'api/v1/edit/shot/frame', 'api/v1/edit/shot/preview',
    'api/v1/edit/native-recipe','api/v1/edit/native-master',
    'api/v1/edit/timeline',
    'api/v1/settings/fillers','api/v1/settings/video-light',
    'api/v1/settings/camera-types','api/v1/settings/camera-subjects','api/v1/settings/camera-musicians',
    'api/v1/settings/camera-roles','api/v1/settings/spherical-landmarks',
    'api/v1/settings/stage-performers'
  ]);
  const showReads = new Set([
    '/montara/show/editor', '/api/v1/show/narrator',
    '/api/v1/show/podcast/plan', '/api/v1/show/story/plan',
    '/api/v1/show/decisions', '/api/v1/show/podcast/program-preview',
    '/api/v1/show/story/program-preview'
  ]);
  const productAllowed=(p,m,q)=>{
    if(p==='/api/v1/wizard/editor-state')return !q.size && ['GET','POST'].includes(m);
    if ([...q.keys()].some(k=>q.getAll(k).length!==1))return false;
    if (q.size) {
      if (m==='GET' && p==='/api/v1/show/source')return q.size===1 && q.has('path') && q.get('path').startsWith('/') && q.get('path').length<=1800;
      return m==='GET' && p==='/montara/music/credits' && q.size===2 && q.get('format')==='json' && q.get('project_id')?.startsWith('/') && q.get('project_id').length<=1800;
    }
    if(p==='/montara/master')return m==='POST';
    if(/^\/montara\/master\/[a-f0-9]{12}$/.test(p))return ['GET','DELETE'].includes(m);
    if(/^\/montara\/master\/[a-f0-9]{12}\/result$/.test(p))return m==='GET';
    if(/^\/montara\/mix\/[a-f0-9]{12}\/reference$/.test(p))return m==='POST';
    if(['/montara/music','/montara/music/link','/montara/music/more'].includes(p))return m==='GET' || m==='POST' && p!=='/montara/music';
    if(p==='/montara/music/import')return m==='POST';
    if(/^\/montara\/music\/file\/[a-f0-9]{64}$/.test(p))return m==='GET';
    if(/^\/montara\/music\/place\/[a-f0-9]{64}$/.test(p))return m==='POST';
    if(p==='/montara/push/photo-stories/upload')return m==='POST';
    if(p==='/montara/push/packs')return m==='POST';
    if(p==='/montara/push/packs/latest')return m==='GET';
    if(/^\/montara\/push\/packs\/[a-f0-9]{32}$/.test(p))return ['GET','PATCH'].includes(m);
    if(/^\/montara\/push\/packs\/[a-f0-9]{32}\/reels\/[1-4]$/.test(p))return m==='PATCH';
    if(/^\/montara\/push\/packs\/[a-f0-9]{32}\/export$/.test(p))return m==='POST';
    if(/^\/montara\/push\/packs\/[a-f0-9]{32}\/(media|reels\/[1-4]\/file)$/.test(p))return m==='GET';
    if(/^\/api\/v1\/show\/(review|audio\/tracks)\/[A-Za-z0-9_-]{1,80}$/.test(p))return m==='PATCH';
    if(p==='/api/v1/show/scenes')return m==='GET';
    if(['/api/v1/show/captions/enabled','/api/v1/show/captions/style'].includes(p))return m==='POST';
    return !['/api/v1/show/captions/enabled','/api/v1/show/captions/style'].includes(p) && /^\/api\/v1\/show\/captions\/[A-Za-z0-9_-]{1,80}$/.test(p) && m==='PATCH';
  };
  const nativePrefix = '/urano/v1/native/rpc/';
  let csrfPromise = null;
  let ensurePromise = null;
  let generation = null;
  let cachedCsrf = null;
  // pagehide cannot wait for session refresh or worker admission. Use only
  // the already authenticated generation; an expired session fails closed.
  window.montaraCancelPageWork = body => {
    if (!cachedCsrf || !generation) return;
    void originalFetch(nativePrefix+'api/v1/wizard/cancel', {
      method:'POST', credentials:'same-origin', keepalive:true, cache:'no-store',
      headers:authHeaders({'Content-Type':'application/json'},cachedCsrf),
      body:JSON.stringify(body)
    }).catch(()=>{});
  };

  const token = () => {
    if (!csrfPromise) {
      csrfPromise = originalFetch('/urano/v1/session/refresh', {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Origin': location.origin }
      }).then(async response => {
        if (!response.ok) throw new Error('Montara session expired');
        const value = await response.json();
        if (!/^[a-f0-9]{64}$/.test(value.csrf || ''))
          throw new Error('Montara CSRF unavailable');
        cachedCsrf = value.csrf;
        return value.csrf;
      }).catch(error => { csrfPromise = null; throw error; });
    }
    return csrfPromise;
  };

  const workStrings = {
  "Language": [
    "Idioma",
    "Sprache",
    "Langue"
  ],
  "Your Projects": [
    "Tus proyectos",
    "Deine Projekte",
    "Vos projets"
  ],
  "Settings": [
    "Ajustes",
    "Einstellungen",
    "Paramètres"
  ],
  "Switch Account": [
    "Cambiar de cuenta",
    "Konto wechseln",
    "Changer de compte"
  ],
  "Log Out": [
    "Cerrar sesión",
    "Abmelden",
    "Se déconnecter"
  ],
  "Search projects": [
    "Buscar proyectos",
    "Projekte suchen",
    "Rechercher des projets"
  ],
  "Close": [
    "Cerrar",
    "Schließen",
    "Fermer"
  ],
  "No projects found.": [
    "No se encontraron proyectos.",
    "Keine Projekte gefunden.",
    "Aucun projet trouvé."
  ],
  "Footage": [
    "Material",
    "Material",
    "Rushes"
  ],
  "Mix": [
    "Mezcla",
    "Mix",
    "Mixage"
  ],
  "Cameras": [
    "Cámaras",
    "Kameras",
    "Caméras"
  ],
  "Edit": [
    "Editar",
    "Bearbeiten",
    "Monter"
  ],
  "Frames": [
    "Fotogramas",
    "Einzelbilder",
    "Images"
  ],
  "Review": [
    "Revisar",
    "Überprüfen",
    "Vérifier"
  ],
  "Captions": [
    "Subtítulos",
    "Untertitel",
    "Sous-titres"
  ],
  "Result": [
    "Resultado",
    "Ergebnis",
    "Résultat"
  ],
  "New project": [
    "Nuevo proyecto",
    "Neues Projekt",
    "Nouveau projet"
  ],
  "Back": [
    "Atrás",
    "Zurück",
    "Retour"
  ],
  "Continue": [
    "Continuar",
    "Weiter",
    "Continuer"
  ],
  "Advanced audio options": [
    "Opciones avanzadas de audio",
    "Erweiterte Audiooptionen",
    "Options audio avancées"
  ],
  "Drop your videos": [
    "Arrastra tus vídeos",
    "Videos hier ablegen",
    "Déposez vos vidéos"
  ],
  "Drop your audio tracks": [
    "Arrastra tus pistas de audio",
    "Audiospuren hier ablegen",
    "Déposez vos pistes audio"
  ],
  "Format": [
    "Formato",
    "Format",
    "Format"
  ],
  "Vertical": [
    "Vertical",
    "Hochformat",
    "Vertical"
  ],
  "Horizontal": [
    "Horizontal",
    "Querformat",
    "Horizontal"
  ],
  "Automatic": [
    "Automático",
    "Automatisch",
    "Automatique"
  ],
  "No branding": [
    "Sin marca",
    "Ohne Branding",
    "Sans marque"
  ],
  "Your session, song by song.": [
    "Tu sesión, canción por canción.",
    "Deine Session, Song für Song.",
    "Votre session, chanson par chanson."
  ],
  "Back to footage": [
    "Volver al material",
    "Zurück zum Material",
    "Retour aux rushes"
  ],
  "Cancel": [
    "Cancelar",
    "Abbrechen",
    "Annuler"
  ],
  "Mix selected songs": [
    "Mezclar canciones seleccionadas",
    "Ausgewählte Songs mischen",
    "Mixer les chansons sélectionnées"
  ],
  "Your cameras": [
    "Tus cámaras",
    "Deine Kameras",
    "Vos caméras"
  ],
  "Song": [
    "Canción",
    "Song",
    "Chanson"
  ],
  "Download this mix": [
    "Descargar esta mezcla",
    "Diesen Mix herunterladen",
    "Télécharger ce mix"
  ],
  "Export video": [
    "Exportar vídeo",
    "Video exportieren",
    "Exporter la vidéo"
  ],
  "Download": [
    "Descargar",
    "Herunterladen",
    "Télécharger"
  ],
  "Save shot": [
    "Guardar plano",
    "Einstellung speichern",
    "Enregistrer le plan"
  ]
};

  document.addEventListener('DOMContentLoaded', async () => {
    const labels = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.parentElement.closest('script, style, input, textarea') &&
          Object.hasOwn(workStrings, node.textContent.trim())) {
        labels.push([node, node.textContent]);
      }
    }
    const response = await originalFetch('/urano/v1/session/account');
    if (!response.ok) return;
    const account = await response.json();
    const accountControl = document.createElement('div');
    accountControl.className = 'montara-work-account';
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'montara-work-avatar';
    trigger.setAttribute('aria-label', 'Google account');
    trigger.setAttribute('popovertarget', 'montaraWorkAccountPanel');
    const initials = (account.name || account.email || 'Google User').trim()
      .split(/\s+/).slice(0, 2).map(word => Array.from(word)[0]).join('').toUpperCase();
    trigger.textContent = initials;
    if (account.picture) {
      const avatar = document.createElement('img');
      avatar.referrerPolicy = 'no-referrer';
      avatar.alt = '';
      avatar.addEventListener('load', () => trigger.replaceChildren(avatar), {once:true});
      avatar.src = account.picture;
    }
    let locale = account.language || 'en';
    const translate = text => workStrings[text]?.[(['es', 'de', 'fr']).indexOf(locale)] || text;
    const refreshLabels = () => {
      document.documentElement.lang = locale;
      for (const [node, original] of labels) {
        node.textContent = original.replace(original.trim(), translate(original.trim()));
      }
      search.placeholder = translate('Search projects');
      search.setAttribute('aria-label', search.placeholder);
      dialog.setAttribute('aria-label', translate('Your Projects'));
      render();
    };
    const menu = document.createElement('div');
    menu.id = 'montaraWorkAccountPanel';
    menu.className = 'montara-work-account-panel';
    menu.setAttribute('popover', 'auto');
    const identity = document.createElement('strong');
    identity.textContent = account.name || 'Google account';
    const email = document.createElement('p');
    email.textContent = account.email || 'Vuelve a iniciar sesión para mostrar tu perfil.';
    const status = document.createElement('div');
    status.setAttribute('role', 'status');
    const button = (label, action) => {
      const control = document.createElement('button');
      control.type = 'button';
      control.textContent = label;
      labels.push([control.firstChild, label]);
      control.addEventListener('click', async () => {
        control.disabled = true;
        try { await action(); }
        catch { status.textContent = 'No se pudo completar la acción. Recarga e inténtalo de nuevo.'; }
        finally { control.disabled = false; }
      });
      return control;
    };
    const logout = async next => {
      const result = await originalFetch('/urano/v1/session/logout', {
        method: 'POST', headers: {'X-Urano-CSRF': await token()}
      });
      if (!result.ok && result.status !== 401) throw new Error('Logout failed');
      location.replace(next);
    };
    // Dialog structure, project search and list presentation from FER PR #189.
    const dialog = document.createElement('dialog');
    dialog.className = 'montara-owner-dialog';
    dialog.setAttribute('aria-label', 'Your Projects');
    const top = document.createElement('div');
    top.className = 'montara-owner-top';
    const title = document.createElement('h2');
    title.textContent = 'Your Projects';
    labels.push([title.firstChild, 'Your Projects']);
    top.append(title, button('Close', () => dialog.close()));
    const search = document.createElement('input');
    search.type = 'search';
    search.placeholder = 'Search projects';
    search.setAttribute('aria-label', 'Search projects');
    const list = document.createElement('ul');
    list.className = 'montara-owner-list';
    const hint = document.createElement('p');
    hint.setAttribute('role', 'status');
    dialog.append(top, search, list, hint);
    dialog.addEventListener('close', () => trigger.focus());
    let rows = [];
    const render = () => {
      const query = search.value.trim().toLowerCase();
      list.replaceChildren();
      let previousKind = '';
      for (const project of rows) {
        const name = project.title || project.name || 'Untitled project';
        if (!name.toLowerCase().includes(query)) continue;
        const kind = project.kind === 'audio' ? 'audio' : 'video';
        if (kind !== previousKind) {
          const heading=document.createElement('li');
          heading.className='montara-owner-project-section';
          heading.textContent=kind==='audio'?'Audio projects':'Video projects';
          list.append(heading);previousKind=kind;
        }
        const item = document.createElement('li');
        item.className = 'montara-owner-project-row';
        const open = document.createElement('button');
        open.type = 'button';
        open.className = 'montara-owner-project-open';
        // Same display name can correspond to several saved projects.
        // Distinguish these directories without changing stored filenames.
        const duplicate=rows.filter(other=>
          other.kind===project.kind &&
          (other.title||other.name||'Untitled project')===name).length>1;
        const folder=project.path?.split('/').pop()?.replace(/\.zuckervid$/,'')||'';
        const uniqueLabel=duplicate
          ? name+(project.kind==='video'&&folder&&folder!==name?' · '+folder:
            ' · '+(project.id?.slice(0,8)||project.modified_at||'saved copy'))
          : name;
        open.textContent = uniqueLabel;
        open.title = `Open saved project: ${name}`;
        open.setAttribute('aria-label', `Open project ${name}`);
        open.addEventListener('click', async () => {
          if (open.disabled || (!project.path && !project.id)) return;
          open.disabled = true;
          hint.textContent = `Opening ${name}…`;
          try {
            await window.montaraFlushRecovery?.();
            if (project.kind === 'audio') {
              const response=await window.fetch(`/montara/mix/projects/${project.id}`,{cache:'no-store'});
              const restored=await response.json().catch(() => ({}));
              if (!response.ok) throw new Error(restored.error?.message || 'Audio sources unavailable');
              sessionStorage.setItem('montara-open-edit',JSON.stringify({audioProject:restored}));
              dialog.close();
              location.assign('/urano/v1/native/');
              return;
            }
            // The path comes from the owner-scoped project listing, never from an input.
            // Backend revalidates it against this owner's project root.
            const result = await window.fetch('/api/v1/wizard/projects/open', {
              method:'POST',headers:{'Content-Type':'application/json'},
              body:JSON.stringify({path:project.path})
            });
            if (!result.ok) throw new Error((await result.json().catch(() => ({}))).message || `Open failed (${result.status})`);
            const response = await window.fetch('/api/v1/project', {cache:'no-store'});
            if (!response.ok) throw new Error(`Project could not be restored (${response.status})`);
            const loaded = await response.json();
            const inputs = loaded.inputs || {};
            const files = [];
            const add = (record, kind) => {
              if (!record || typeof record.path !== 'string' || !record.path) return;
              files.push({id:crypto.randomUUID(),name:record.path.split('/').pop(),kind,
                path:record.path,duration:record.duration || 0});
            };
            for (const record of (Array.isArray(inputs.videos) ? inputs.videos : [])) add(record,'video');
            add(inputs.master,'master');
            add(inputs.songs,'songs');
            if (Array.isArray(inputs.audio)) for (const record of inputs.audio) add(record,'master');
            const recoveryResponse=await window.fetch('/api/v1/wizard/editor-state',{cache:'no-store'});
            if(!recoveryResponse.ok)throw new Error('Could not load saved editor state');
            const recovery=await recoveryResponse.json();
            const target = {
              project:project.path,platform:loaded.settings?.wizard?.platform || 'youtube',
              step:recovery.state?.step || 'footage',name:loaded.name || name,files
            };
            sessionStorage.setItem('montara-open-edit',JSON.stringify(target));
            dialog.close();
            location.assign('/urano/v1/native/?resume=saved');
          } catch (error) {
            hint.textContent = error.message || `Could not open ${name}`;
            open.disabled = false;
          }
        });
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'montara-owner-project-delete';
        remove.textContent = '×';
        remove.title = `Delete project ${name} (keep exported files)`;
        remove.setAttribute('aria-label', `Delete project ${name}`);
        remove.addEventListener('click', async () => {
          if (remove.disabled || (!project.path && !project.id)) return;
          if (!window.confirm(`Delete the saved project “${name}”?\n\nExported files will be kept. This cannot be undone.`)) return;
          remove.disabled = true;
          open.disabled = true;
          hint.textContent = `Deleting ${name}…`;
          try {
            const isAudio = project.kind === 'audio';
            const result=await window.fetch(isAudio ?
              `/montara/mix/projects/${project.id}/delete` : '/api/v1/wizard/projects/delete', {
              method:'POST',headers:{'Content-Type':'application/json'},
              body:JSON.stringify(isAudio ? {revision:project.revision,keep_exports:true} :
                {path:project.path,keep_exports:true})
            });
            if (!result.ok) {
              const failure=await result.json().catch(() => ({}));
              const message=failure.message || failure.error?.message ||
                (typeof failure.error==='string' ? failure.error : '') ||
                `Delete failed (${result.status})`;
              // A local retirement may have succeeded before the cloud
              // acknowledgement failed. Reconcile with the authoritative
              // Owner list rather than leaving a dead row that retries 403.
              try {
                const url=isAudio?'/montara/mix/projects':'/api/v1/wizard/projects';
                const fresh=await window.fetch(url,{cache:'no-store'});
                if(fresh.ok){
                  const projects=(await fresh.json()).projects;
                  if(Array.isArray(projects)){
                    rows=[...rows.filter(entry=>entry.kind!==project.kind),
                      ...projects.map(entry=>({...entry,kind:project.kind}))];
                    render();
                  }
                }
              } catch { /* Preserve original failure; no automatic retry. */ }
              throw new Error(message);
            }
            rows = rows.filter(entry => project.kind === 'audio' ? entry.id !== project.id : entry.path !== project.path);
            try {
              const saved = JSON.parse(sessionStorage.getItem('montara-open-edit') || 'null');
              if (saved?.project === project.path) sessionStorage.removeItem('montara-open-edit');
            } catch { /* optional */ }
            render();
            hint.textContent = `Deleted ${name}; exported files kept.`;
          } catch (error) {
            hint.textContent = error.message || `Could not delete ${name}`;
            remove.disabled = false;
            open.disabled = false;
          }
        });
        item.append(open,remove);
        list.append(item);
      }
      hint.textContent = rows.some(project => (project.title || project.name || 'Untitled project').toLowerCase().includes(query)) ? '' : translate('No projects found.');
    };
    search.addEventListener('input', render);
    const projects = button('Your Projects', async () => {
      const result = await window.fetch('/api/v1/wizard/projects', {cache:'no-store'});
      if (!result.ok) throw new Error('Projects unavailable');
      const videos=(await result.json()).projects || [];
      const audioResponse=await window.fetch('/montara/mix/projects',{cache:'no-store'});
      if (!audioResponse.ok) throw new Error('Audio projects unavailable');
      const audios=(await audioResponse.json()).projects || [];
      rows = [...audios.map(project=>({...project,kind:'audio'})),
              ...videos.map(project=>({...project,kind:'video'}))];
      search.value = '';
      render();
      menu.hidePopover();
      dialog.showModal();
      search.focus();
    });
    const settings = button('Settings', () => {
      const options = document.getElementById('stageAudioOptions');
      menu.hidePopover();
      options.open = true;
      options.querySelector('summary').focus();
      options.scrollIntoView({block:'nearest'});
    });
    menu.addEventListener('beforetoggle', () => {
      const options = document.getElementById('stageAudioOptions');
      settings.hidden = !options?.getClientRects().length;
    });
    const language = document.createElement('label');
    language.append('Language ');
    labels.push([language.firstChild, 'Language ']);
    const select = document.createElement('select');
    for (const [code, name] of Object.entries({en:'English', es:'Español', de:'Deutsch', fr:'Français'})) {
      select.append(new Option(name, code));
    }
    select.value = locale;
    select.addEventListener('change', async () => {
      select.disabled = true;
      try {
        const response = await originalFetch('/urano/v1/session/language', {
          method:'POST',
          headers:{'Content-Type':'application/json', 'X-Urano-CSRF':await token()},
          body:JSON.stringify({language:select.value})
        });
        if (!response.ok) throw new Error('Language unavailable');
        locale = (await response.json()).language;
        refreshLabels();
      } catch {
        select.value = locale;
        status.textContent = 'Could not save language.';
      } finally { select.disabled = false; }
    });
    language.append(select);
    menu.append(identity, email, language, projects, settings);
    if (typeof window.montaraCommercialOpen === 'function') {
      menu.append(button('Plans', async () => {
        menu.hidePopover?.();
        await window.montaraCommercialOpen(async plan => {
          const response=await originalFetch('/urano/v1/commercial/checkout',{
            method:'POST',headers:{'Content-Type':'application/json','X-Urano-CSRF':await token()},
            body:JSON.stringify({plan})
          });
          const doc=await response.json();
          if(!response.ok)throw new Error(doc.error||'Checkout unavailable');
          const url=new URL(doc.url);
          if(url.origin!=='https://checkout.stripe.com')throw new Error('Unexpected checkout destination');
          location.assign(url.href);
        }, async () => {
          const response=await originalFetch('/urano/v1/commercial/portal',{
            method:'POST',headers:{'Content-Type':'application/json','X-Urano-CSRF':await token()},body:'{}'
          });
          const doc=await response.json();
          if(!response.ok)throw new Error(doc.error||'Billing portal unavailable');
          const url=new URL(doc.url);
          if(url.origin!=='https://billing.stripe.com')throw new Error('Unexpected billing destination');
          location.assign(url.href);
        });
      }));
    }
    menu.append(button('Switch Account', () => logout('/urano/v1/google/start')),
      button('Log Out', () => logout('/urano/v1/session/signed-out')), status);
    accountControl.append(trigger, menu);
    (document.querySelector("header.top") || document.body).append(accountControl);
    document.body.append(dialog);
    refreshLabels();
  });

  const ensure = () => {
    if (!ensurePromise) {
      ensurePromise = token().then(async csrf => {
        for (;;) {
        const response = await originalFetch('/urano/v1/native/ensure', {
          method:'POST', cache:'no-store', credentials:'same-origin',
          headers: { 'X-Urano-CSRF':csrf, 'Origin':location.origin }
        });
        if (!response.ok) {
          const msg = (await response.json().catch(() => ({}))).error;
          throw new Error(typeof msg === 'string' ? msg :
            'Your private Montara workspace is unavailable');
        }
        const value = await response.json();
        if(response.status===202 && value.state==='preparing'){
          window.dispatchEvent?.(new CustomEvent('montara-workspace-preparing'));
          await new Promise(resolve=>setTimeout(resolve,1000));
          continue;
        }
        if (value.state !== 'ready' ||
            !Number.isSafeInteger(value.generation) ||
            value.generation < 1)
          throw new Error('Private worker verification failed');
        generation = value.generation;
        return generation;
        }
      }).catch(error => { ensurePromise = null; throw error; });
    }
    return ensurePromise;
  };

  // The full-session editor uses these exact endpoints. Unknown Music paths,
  // query formats and methods stay fail-closed at BOTH browser and server.
  const sessionAllowed = (path, method, params) => {
    if (path === '/montara/session')
      return method === 'POST' && params.size === 0;
    if (path === '/montara/session/latest')
      return method === 'GET' && params.size === 0;
    const found = /^\/montara\/session\/([a-f0-9]{12})(?:\/(.*))?$/.exec(path);
    if (!found) return false;
    const suffix = found[2] || '';
    const noQuery = params.size === 0;
    if (method === 'GET' && noQuery &&
        (!suffix || ['video-source','waveform','results.zip'].includes(suffix)))
      return true;
    if (method === 'POST' && noQuery && [
      'cancel','include','prepare','render','songs','save-mix','video-master',
      'originals','local-result','suggest'
    ].includes(suffix)) return true;
    if (suffix === 'mix-preview' && method === 'POST' && noQuery)
      return true;
    if (suffix === 'mix-preview' && method === 'GET')
      return params.size===1 && params.has('song') &&
        params.getAll('song').length===1 &&
        /^[1-9][0-9]{0,3}$/.test(params.get('song'));
    if (/^mix-preview\/result\/[1-9][0-9]{0,3}$/.test(suffix) &&
        method==='GET' && noQuery)return true;
    if (suffix === 'listen' && (method === 'GET' || method === 'HEAD')) {
      if (noQuery) return true;
      return method === 'GET' && params.size === 2 &&
        ['start','end'].every(k => params.has(k) && params.getAll(k).length === 1 &&
        /^[0-9]{1,9}(?:\.[0-9]{1,6})?$/.test(params.get(k)));
    }
    if (method !== 'GET') return false;
    if (suffix === 'originals' || suffix === 'local-plan') {
      if (suffix === 'originals' && noQuery) return true;
      if (suffix === 'originals' && params.size === 1 && params.has('song'))
        return /^[1-9][0-9]{0,3}$/.test(params.get('song'));
      return params.size >= 3 && params.size <= 4 &&
        [...params.keys()].every(k => ['song','start','end','name'].includes(k)) &&
        ['song','start','end'].every(k => params.getAll(k).length === 1 &&
          (k === 'song' ? /^[1-9][0-9]{0,3}$/.test(params.get(k)) :
            /^[0-9]{1,9}(?:\.[0-9]{1,6})?$/.test(params.get(k)))) &&
        (!params.has('name') || params.getAll('name').length === 1 &&
          params.get('name').length <= 80);
    }
    if (/^result\/[1-9][0-9]{0,3}$/.test(suffix)) {
      if (noQuery) return true;
      return params.size === 1 &&
        (params.get('download') === '1' && params.getAll('download').length === 1 ||
        /^[0-9]{1,6}$/.test(params.get('v') || '') &&
          params.getAll('v').length === 1);
    }
    return false;
  };

  const mixAllowed = (path, method, params) => {
    if (path === '/montara/mix') return method === 'POST' && params.size === 0;
    const items = path.split('/');
    if (items[0] || items[1] !== 'montara' || items[2] !== 'mix' ||
        !/^[a-f0-9]{12}$/.test(items[3] || '')) return false;
    const noQuery = params.size === 0;
    const safeName = raw => {
      let value;
      try { value = decodeURIComponent(raw); } catch { return false; }
      return value.length >= 1 && value.length <= 180 &&
        value !== '.' && value !== '..' && !value.includes('..') &&
        !value.includes('/') && !value.includes(String.fromCharCode(92)) &&
        value[0] !== '.' && value[0] !== ' ' && !value.endsWith(' ') &&
        [...value].every(char => char.charCodeAt(0) >= 32 && char !== '#');
    };
    if (items.length === 4) return method === 'GET' && noQuery;
    if (items.length === 5 && items[4] === 'render')
      return method === 'POST' && noQuery;
    if (items.length === 6 && items[4] === 'reference' && items[5] === 'link')
      return ['GET','POST'].includes(method) && noQuery;
    if (method !== 'GET') return false;
    if (items.length === 5 && items[4] === 'result') {
      if (noQuery) return true;
      return params.size === 1 && params.has('download_name') &&
        params.getAll('download_name').length === 1 &&
        params.get('download_name').length <= 80 &&
        safeName(params.get('download_name'));
    }
    if (items.length === 6 && items[4] === 'track' && safeName(items[5]))
      return noQuery || (params.size === 1 && params.get('format') === 'wav' &&
        params.getAll('format').length === 1);
    if (items.length === 7 && items[4] === 'fx' &&
        ['reverb','delay'].includes(items[5]) && safeName(items[6]))
      return noQuery;
    return false;
  };

  const route = (input, method = 'GET') => {
    const raw = typeof input === 'string' ? input :
      input instanceof URL ? input.href : input?.url;
    if (typeof raw !== 'string') return null;
    const address = new URL(raw, location.href);
    if (address.origin !== location.origin) return null;
    const p = address.pathname;
    if (!p.startsWith('/api/v1/') && !p.startsWith('/montara/'))
      return null;
    // Match the server's single-valued query contract. Duplicate keys must
    // never be interpreted differently by the bridge and the private gate.
    if ([...address.searchParams.keys()].some(k=>address.searchParams.getAll(k).length!==1))
      return {kind:'blocked'};
    if (!address.hash && productAllowed(p,method,address.searchParams))
      return {kind:'worker',path:nativePrefix+p.slice(1)+address.search};
    if (showReads.has(p))
      return method==='GET' && !address.search && !address.hash ?
        {kind:'worker',path:nativePrefix+p.slice(1)} : {kind:'blocked'};
    if (p === '/montara/version'  && method === 'GET')
      return { kind:'metadata', data:{version:'Montara Owner Beta'} };
    // Real version from this LAB's root-verified Engine pin. Never lie about
    // the installed Mac Companion or offer a nonexistent local installer.
    if (p === '/montara/companion/version' && method === 'GET' &&
        !address.search && !address.hash)
      return {kind:'worker',path:nativePrefix+'montara/companion/version'};
    // Original sample fixtures are not enrolled in private Owner data roots.
    // Fail transparently without offering shared filesystem paths to users.
    if (p === '/montara/samples' && method === 'GET' && !address.hash) {
      const params=address.searchParams;
      if (params.size === 2 && params.has('platform') &&
          params.getAll('platform').length===1 &&
          ['youtube','reel','show'].includes(params.get('platform')) &&
          params.has('variant') && params.getAll('variant').length===1 &&
          /^[a-z0-9_-]{0,32}$/.test(params.get('variant')))
        return {kind:'metadata',sampleUnavailable:true,
                data:{enabled:false,reason:'Example media is not installed in private LAB JM.'}};
      return {kind:'blocked'};
    }
    const operation = p.substring(1);
    if (routes.has(operation)) {
      const readOnly = new Set([
        'api/v1/wizard/projects','api/v1/wizard/status','api/v1/project',
        'montara/recovery/latest','api/v1/artifacts/sync',
        'api/v1/wizard/compose-base','api/v1/wizard/result',
        'api/v1/wizard/review','api/v1/edit/shot/frame',
        'api/v1/edit/native-recipe','api/v1/edit/native-master',
        'api/v1/wizard/spherical-source-frame','api/v1/wizard/spherical-preview',
        'api/v1/captions/auto-read/status'
      ]);
      const methods = readOnly.has(operation) ? ['GET'] :
        ['montara/uploads','montara/branding','montara/logo','api/v1/wizard/compose'].includes(operation) ? ['GET','POST'] :
        ['api/v1/edit/shot','api/v1/edit/timeline'].includes(operation) ? ['GET','PATCH'] : ['POST'];
      if (!methods.includes(method)) return {kind:'blocked'};
    }
    const sessionRoute = sessionAllowed(p,method,address.searchParams);
    const mixerRoute = mixAllowed(p,method,address.searchParams);
    const resumable = /^montara\/uploads\/[a-f0-9]{32}(?:\/finish)?$/.test(operation);
    const audioRoute = operation === 'montara/audio' && method === 'GET';
    const audioProjectRoute = (operation === 'montara/mix/projects' &&
      ['GET','POST'].includes(method)) ||
      (/^montara\/mix\/projects\/[a-f0-9]{32}$/.test(operation) && method === 'GET') ||
      (/^montara\/mix\/projects\/[a-f0-9]{32}\/delete$/.test(operation) && method === 'POST');
    const nativeSource = /^api\/v1\/edit\/native-source\/[0-9]{1,3}$/.test(
      operation) && (method==='HEAD' || method==='GET');
    const reviewedPreview = /^api\/v1\/wizard\/review\/preview\/[0-9]{1,5}$/.test(operation);
    const reviewedThumbnail = /^api\/v1\/wizard\/review\/thumbnail\/(?:assets-v2|[a-f0-9]{16,128})\/[A-Za-z0-9_.-]{1,180}$/.test(operation);
    if (address.hash || (!routes.has(operation) && !audioRoute && !resumable &&
                         !reviewedPreview && !reviewedThumbnail && !nativeSource &&
                         !sessionRoute && !mixerRoute && !audioProjectRoute))
      return {kind:'blocked'};
    const params = address.searchParams;
    const sphericalSource = params.get('source') || '';
    // Only Owner Uploads videos may request a panorama. The Engine checks
    // that the exact source is registered in the current project as well.
    const sphericalQuery = operation==='api/v1/wizard/spherical-source-frame' &&
      method==='GET' && params.size===1 && params.getAll('source').length===1 &&
      /^\/var\/lib\/private\/(?:montara-h4-jmlab-owners-v1\/montara-h4-jmlab-owner-[a-f0-9]{40}|montara-[a-z0-9-]{1,80})\/Uploads\/[a-f0-9]{32}\/[^/\\\x00-\x1f\x7f]{1,255}\.(mp4|mov|m4v|mkv|webm|avi|insv)$/i.test(sphericalSource);
    if (operation==='api/v1/wizard/spherical-source-frame' && !sphericalQuery)
      return {kind:'blocked'};
    const spherePreview = operation==='api/v1/wizard/spherical-preview' && method==='GET' &&
      params.has('source') && params.getAll('source').length===1 &&
      /^\/var\/lib\/private\/(?:montara-h4-jmlab-owners-v1\/montara-h4-jmlab-owner-[a-f0-9]{40}|montara-[a-z0-9-]{1,80})\/Uploads\/[a-f0-9]{32}\/[^/\\\x00-\x1f\x7f]{1,255}\.(mp4|mov|m4v|mkv|webm|avi|insv)$/i.test(sphericalSource) &&
      params.size>=2 && params.size<=9 &&
      [...params.keys()].every(k=>['source','shot','yaw','pitch','fov','roll','projection_preset','projection_control','time_sec'].includes(k)) &&
      ['yaw','pitch','fov','roll','time_sec'].every(k=>!params.has(k) ||
        /^-?[0-9]{1,6}(?:\.[0-9]{1,6})?$/.test(params.get(k)||'')) &&
      ['shot','projection_preset','projection_control'].every(k=>!params.has(k) ||
        /^[A-Za-z0-9_-]{1,32}$/.test(params.get(k)||''));
    if (operation==='api/v1/wizard/spherical-preview' && !spherePreview)
      return {kind:'blocked'};
    if (operation==='montara/logo' && !((method==='GET') || (method==='POST' && !address.search)))
      return {kind:'blocked'};
    if (operation==='api/v1/captions/auto-read' && (method!=='POST' || address.search)) return {kind:'blocked'};
    if (operation==='api/v1/captions/auto-read/status' && (method!=='GET' || address.search)) return {kind:'blocked'};
    if (operation==='api/v1/wizard/compose' && (!['GET','POST'].includes(method) || address.search)) return {kind:'blocked'};
    const renderMedia = ['api/v1/wizard/compose-base','api/v1/wizard/result'].includes(operation);
    const renderQuery = renderMedia && method==='GET' &&
      [...params.keys()].every(k=>k==='t' || (k==='download_name' && operation.endsWith('/result'))) &&
      [...params.keys()].every(k=>params.getAll(k).length===1) &&
      (!params.has('t') || /^[0-9]{1,16}$/.test(params.get('t'))) &&
      (!params.has('download_name') || /^[^/\\\x00-\x1f\x7f]{1,100}\.mp4$/.test(params.get('download_name')));
    if (renderMedia && !renderQuery) return {kind:'blocked'};
    const isStatus = operation === 'api/v1/wizard/status' &&
      params.size === 1 && params.has('project_id') &&
      (params.get('project_id')||'').length <= 4096;
    const review = operation === 'api/v1/wizard/review' &&
      params.size >= 1 && params.size <= 2 &&
      [...params.keys()].every(key => key === 'render' || key === 'shot') &&
      ['0','1'].includes(params.get('render')) &&
      (!params.has('shot') || /^[0-9]{1,5}$/.test(params.get('shot')||''));
    const versionQuery = (reviewedPreview || reviewedThumbnail) &&
      params.size === 1 && params.has('v') &&
      /^[A-Za-z0-9_.-]{0,80}$/.test(params.get('v')||'');
    const readyPreviewQuery=reviewedPreview && params.size===2 && params.get("ready")==="1" && /^[a-f0-9]{8}$/.test(params.get("v")||"");
    const fullShotQuery = reviewedPreview && params.has('full') && params.get('full')==='1' &&
      [...params.keys()].every(k=>['v','full'].includes(k)) &&
      (!params.has('v') || /^[A-Za-z0-9_.-]{0,80}$/.test(params.get('v')||''));
    const nativeExportQuery = (operation==='api/v1/edit/native-recipe' ||
      operation==='api/v1/edit/native-master' || nativeSource) &&
      (method==='GET' || (nativeSource && method==='HEAD')) &&
      params.has('project_id') && !!params.get('project_id') &&
      params.get('project_id').startsWith('/') &&
      params.get('project_id').length<=1800 &&
      params.size === (operation==='api/v1/edit/native-recipe'?1:2) &&
      (operation==='api/v1/edit/native-recipe' ||
       (params.has('revision') &&
        /^[a-f0-9]{20}$/.test(params.get('revision')||'')));
    if ((operation==='api/v1/edit/native-recipe' ||
         operation==='api/v1/edit/native-master' || nativeSource) &&
        !nativeExportQuery) return {kind:'blocked'};
    const timelineQuery = operation==='api/v1/edit/timeline' &&
      method==='GET' && params.size===1 && ['music','show','podcast','story'].includes(params.get('kind'));
    const timelineWrite = operation==='api/v1/edit/timeline' &&
      method==='PATCH' && !address.search;
    if (operation==='api/v1/edit/timeline' && !(timelineQuery || timelineWrite))
      return {kind:'blocked'};
    const shotQuery = operation==='api/v1/edit/shot' &&
      method==='GET' && params.size===1 && params.has('index') &&
      /^[0-9]{1,4}$/.test(params.get('index')||'');
    const shotFrame = operation==='api/v1/edit/shot/frame' &&
      method==='GET' && params.size===3 &&
      [...params.keys()].every(k=>['index','choice','revision'].includes(k)) &&
      /^[0-9]{1,4}$/.test(params.get('index')||'') &&
      /^[0-9]{1,4}$/.test(params.get('choice')||'') &&
      Number(params.get('choice'))<=4095 &&
      /^[a-f0-9]{20}$/.test(params.get('revision')||'');
    if (operation==='api/v1/edit/shot' &&
        !((method==='PATCH' && !address.search) || shotQuery))
      return {kind:'blocked'};
    if (operation==='api/v1/edit/shot/frame' && !shotFrame)
      return {kind:'blocked'};
    const logoQuery = operation==='montara/logo' && method==='GET' &&
      params.size===1 && /^[0-9]{1,16}$/.test(params.get('t')||'');
    const audioQuery = audioRoute && params.size === 1 &&
      params.has('path') && !!params.get('path') &&
      params.get('path').startsWith('/') && params.get('path').length <= 1800;
    if (audioRoute && !audioQuery) return {kind:'blocked'};
    if (address.search && !renderQuery && !logoQuery && !isStatus && !review && !versionQuery && !readyPreviewQuery && !fullShotQuery && !audioQuery && !shotQuery && !shotFrame && !nativeExportQuery && !timelineQuery && !sessionRoute && !mixerRoute && !sphericalQuery && !spherePreview)
      return {kind:'blocked'};
    return {kind:'worker', path:nativePrefix + operation + address.search};
  };

  function authHeaders(base, csrf) {
    const h = new Headers(base || {});
    h.set('X-Urano-CSRF', csrf);
    if (generation) h.set('X-Montara-Engine-Generation', String(generation));
    return h;
  }

  // Chema probes Latest at JS startup. Do not wake a cloud worker merely
  // because Google login displayed the Home/Music/Video intro. Resolve the
  // original promise when the genuine Footage/Stage screen is entered.
  let footagePromise = null;
  const whenFootageIsVisible = () => {
    const element = document.getElementById('footage');
    if (!element || !element.hidden) return Promise.resolve();
    if (!footagePromise) {
      footagePromise = new Promise(resolve => {
        const observer = new MutationObserver(() => {
          if (element.hidden) return;
          observer.disconnect();
          resolve();
        });
        observer.observe(element, {attributes:true,attributeFilter:['hidden']});
      });
    }
    return footagePromise;
  };

  // Chema places original thumbnails directly in the review JSON. Native
  // <img>/<video> cannot attach Owner CSRF, so convert ONLY approved media
  // to local blob URLs fetched through the same authenticated gateway.
  const reviewBlobs = new Map();
  const reviewBlob = async (nativeUrl, active=()=>true) => {
    if (!reviewBlobs.has(nativeUrl)) {
      const promise = (async () => {
        const hoverVideo = /^\/api\/v1\/wizard\/review\/preview\/[0-9]{1,5}(?:\?|$)/.test(new URL(nativeUrl,location.href).pathname+new URL(nativeUrl,location.href).search);
        let response;
        // The Engine now queues cold 360/flat hover clips and returns 202
        // immediately. Retry the exact same verified Owner route; never
        // download JSON as video/mp4, or expose a media URL without CSRF.
        for (let attempt=0;attempt<150;attempt++) {
          if (!active()) throw new Error('Preview canceled');
          response=await window.fetch(nativeUrl,{cache:'no-store'});
          if (hoverVideo && response.status===202) {
            await response.body?.cancel();
            await new Promise(resolve=>setTimeout(resolve,1000));
            continue;
          }
          break;
        }
        if (!active()) throw new Error('Preview canceled');
        // HTTP 202 is technically response.ok, but its JSON body is NOT an
        // MP4. Never make a blob: video URL from an unready queue response
        // even after the final poll; never spin forever on a stuck queue.
        if (hoverVideo && response?.status===202)
          throw new Error('Preview still preparing. Please retry.');
        if (!response?.ok) throw new Error('Private Stage preview unavailable');
        if (hoverVideo && !['video/mp4','application/octet-stream'].includes(
            (response.headers.get('Content-Type')||'').split(';')[0].trim().toLowerCase()))
          throw new Error('Preview response is not an MP4');
        const length=Number(response.headers.get('Content-Length')||0);
        if (length > 128*1024*1024)
          throw new Error('Private preview exceeds browser memory limit');
        const blob=await response.blob();
        if (blob.size > 128*1024*1024)
          throw new Error('Private preview exceeds browser memory limit');
        return URL.createObjectURL(blob);
      })();
      reviewBlobs.set(nativeUrl,promise);
      promise.catch(()=>{if(reviewBlobs.get(nativeUrl)===promise)
        reviewBlobs.delete(nativeUrl);});
    }
    return reviewBlobs.get(nativeUrl);
  };
  // Return review metadata immediately. The existing HTMLImageElement
  // bridge authenticates each private thumbnail only when IntersectionObserver
  // assigns its src. Eager blob conversion previously held the entire
  // review response behind every image (up to 200 requests at once).

  // The browser may restore older upload path strings after a private worker
  // restart/migration. The authenticated /finish endpoint is idempotent for
  // completed uploads and returns the current Owner-local canonical path.
  // Recover those paths without reuploading bytes or trusting browser file
  // locations. Never use one Owner's files as another Owner's fallback.
  const canonicalUploads=new Map();
  const canonicalAudioForSession=async init => {
    if (typeof init?.body !== 'string' || init.body.length>256000)
      return init;
    let body;
    try {body=JSON.parse(init.body);}catch{return init;}
    if (!body || !Array.isArray(body.tracks) ||
        body.tracks.length<1 || body.tracks.length>128 ||
        !body.tracks.every(t=>typeof t==='string' && t.length<4096))
      return init;
    let changed=false;
    const normalized=[];
    for (const path of body.tracks) {
      const match=/\/Uploads\/([a-f0-9]{32})\/([^/]+)$/.exec(path);
      if (!match || match[2].includes('..')) {
        normalized.push(path); continue;
      }
      const id=match[1];
      let current=canonicalUploads.get(id);
      if (!current) {
        // POST finish is safe and read-only once complete. The original
        // upload endpoint verifies the id against this private worker root.
        const response=await window.fetch('/montara/uploads/'+id+'/finish',{
          method:'POST',headers:{'Content-Type':'application/json'},
          body:'{}'
        });
        if (!response.ok)
          throw new Error('A previously uploaded audio track is not complete. Retry the unfinished track.');
        const result=await response.json();
        // A lossless Companion upload starts as *.wav.opus and finishes as
        // *.wav. The path's original filename MUST NOT match the restored
        // filename. Verify the complete, single file returned by this Owner
        // worker for exactly this upload ID instead; never trust a caller-
        // supplied path or a file in another owner's root.
        const restored=[...(result.songs||[]),...(result.master||[])].filter(
          x => {
            // Pinned Engine classify_paths returns filename, not name.
            // Compact-preview registration instead returns name.
            // Never guess a filename from the stale browser path.
            const filename=typeof x.filename==='string' ? x.filename : x.name;
            return typeof x.path==='string' && typeof filename==='string' &&
              new RegExp('/Uploads/'+id+'/[^/]+$').test(x.path) &&
              x.path.endsWith('/'+filename) &&
              /\.(wav|flac|mp3|aiff?|m4a|ogg)$/i.test(filename);
          });
        if (restored.length!==1)
          throw new Error('Cannot verify the finished audio upload in this private project.');
        current=restored[0].path;
        canonicalUploads.set(id,current);
      }
      normalized.push(current);
      if (current!==path) changed=true;
    }
    const unique=[...new Set(normalized)];
    if (unique.length!==normalized.length)changed=true;
    // Music sessions identify tracks by filename stem; two distinct paths
    // with the same stem cannot be mixed safely without an explicit rename.
    // Never silently drop genuinely different audio just to create a job.
    const stems=new Map();
    for (const value of unique) {
      const name=value.slice(value.lastIndexOf('/')+1);
      const stem=name.replace(/\.[^.]+$/,'').toLowerCase();
      if (stems.has(stem) && stems.get(stem)!==value)
        throw new Error('Two different audio uploads have the same filename. Keep one copy of each track before starting the song review.');
      stems.set(stem,value);
    }
    if (!changed)return init;
    // Track IDs/file metadata remain unchanged. Only canonical private paths
    // and exact duplicate selections are repaired.
    console.info('Montara verified existing audio uploads for this session');
    return {...init,body:JSON.stringify({...body,tracks:unique})};
  };

  window.fetch = async (input, init={}) => {
    const method = String(init.method || input?.method || 'GET').toUpperCase();
    const selected = route(input,method);
    if (!selected) return originalFetch(input, init);
    if (selected.kind === 'blocked')
      throw new Error('Original Montara operation not enabled in this private beta');
    if (selected.kind === 'metadata') {
      if (selected.sampleUnavailable) {
        const hint=document.getElementById('footageHint');
        if (hint) hint.textContent=selected.data.reason;
      }
      return new Response(JSON.stringify(selected.data), {
        status:200, headers:{'Content-Type':'application/json',
                            'Cache-Control':'no-store'}
      });
    }
    // Initial GET from full-session.js is a non-blocking probe. It must not
    // start a VM worker while Home/Video/Music navigation is still visible.
    if (selected.path.startsWith(nativePrefix + 'montara/recovery/latest')) {
      await whenFootageIsVisible();
    }
    let effectiveInit=init;
    if (selected.path===nativePrefix+'montara/session' && method==='POST') {
      try {
        effectiveInit=await canonicalAudioForSession(init);
      } catch (error) {
        // This is an upload/selection validation failure, not a lost server
        // connection. Return a structured client error to the original UI.
        return new Response(JSON.stringify({error:{message:
          String(error?.message || 'Cannot verify the audio tracks.')}}),{
          status:409,headers:{'Content-Type':'application/json',
                              'Cache-Control':'no-store'}});
      }
    }
    const csrf = await token();
    await ensure();
    const headers = authHeaders(effectiveInit.headers || input?.headers, csrf);
    // H4's public edge rejects PATCH. POST to one dedicated owner-authenticated
    // save alias; only the private gateway maps it to Chema's original PATCH.
    const shotSave=method==='PATCH' &&
      selected.path===nativePrefix+'api/v1/edit/shot';
    const timelineSave=method==='PATCH' &&
      selected.path===nativePrefix+'api/v1/edit/timeline';
    const productSave=method==='PATCH' && productAllowed('/'+selected.path.slice(nativePrefix.length),method,new URL(location.origin).searchParams);
    const response = await originalFetch(
      productSave ? selected.path+'/save' : shotSave ? nativePrefix+'api/v1/edit/shot/save' :
      timelineSave ? nativePrefix+'api/v1/edit/timeline/save' : selected.path, {
      ...effectiveInit, method:(shotSave||timelineSave||productSave)?'POST':method, headers,
      credentials:'same-origin', cache:'no-store'
    });
    const next = Number(response.headers.get('X-Montara-Engine-Generation'));
    if (Number.isSafeInteger(next) && next > 0) generation = next;
    return response;
  };

  if (typeof HTMLVideoElement !== 'undefined' &&
      typeof HTMLMediaElement !== 'undefined') {
    const descriptor=Object.getOwnPropertyDescriptor(
      HTMLMediaElement.prototype,'src');
    if (descriptor?.get && descriptor?.set) {
      const pending=new WeakMap();
      Object.defineProperty(HTMLVideoElement.prototype,'src',{
        configurable:true,enumerable:descriptor.enumerable,
        get(){return pending.get(this)?.original || descriptor.get.call(this);},
        set(value) {
          const original=String(value);
          const selected=route(original,'GET');
          if (!selected || selected.kind!=='worker' ||
              !(selected.path.startsWith(nativePrefix+'api/v1/show/source?') ||
                /^\/urano\/v1\/native\/rpc\/montara\/push\/packs\/[a-f0-9]{32}\/media$/.test(selected.path) ||
                selected.path.startsWith(nativePrefix+'api/v1/wizard/review/preview/') ||
                /^api\/v1\/wizard\/(?:compose-base|result)(?:\?|$)/.test(selected.path.slice(nativePrefix.length)))) {
            pending.delete(this);
            return descriptor.set.call(this,value);
          }
          const task={original};
          pending.set(this,task);
          // No src attribute means loading/empty; src='' produces a native
          // media error before the authenticated blob has arrived.
          this.pause?.();this.removeAttribute('src');this.load?.();
          reviewBlob(original,()=>pending.get(this)===task).then(url=>{
            if (pending.get(this)!==task) return;
            descriptor.set.call(this,url);
            this.load();
          }).catch(()=>{
            if(pending.get(this)===task)this.dispatchEvent(new Event('error'));
          });
        }
      });
    }
  }

  // The original cut editor loads individual JPEG frames through new Image().
  // Only the reviewed shot/frame GET is resolved to a private bounded blob;
  // we never expose the Owner CSRF token in a URL or serve the source openly.
  if (typeof HTMLImageElement !== 'undefined') {
    const descriptor=Object.getOwnPropertyDescriptor(
      HTMLImageElement.prototype,'src');
    if (descriptor?.get && descriptor?.set) {
      const pending=new WeakMap();
      Object.defineProperty(HTMLImageElement.prototype,'src',{
        configurable:true,enumerable:descriptor.enumerable,
        get(){return pending.get(this)?.original || descriptor.get.call(this);},
        set(value) {
          const original=String(value);
          const selected=route(original,'GET');
          if (!selected || selected.kind!=='worker' ||
              !selected.path.startsWith(nativePrefix+'api/v1/edit/shot/frame?') &&
              !selected.path.startsWith(nativePrefix+'api/v1/wizard/spherical-preview?') &&
              !selected.path.startsWith(nativePrefix+'api/v1/wizard/review/thumbnail/')) {
            pending.delete(this);
            return descriptor.set.call(this,value);
          }
          const task={original};
          pending.set(this,task);
          // No src attribute means loading/empty; src='' produces a native
          // media error before the authenticated blob has arrived.
          this.pause?.();this.removeAttribute('src');this.load?.();
          reviewBlob(original).then(url=>{
            if (pending.get(this)!==task) return;
            descriptor.set.call(this,url);
          }).catch(()=>{
            if(pending.get(this)===task)this.dispatchEvent(new Event('error'));
          });
        }
      });
    }
  }

  // These paths are already constrained by mixAllowed AND the server's
  // typed mix-media contract. Native audio/anchor elements cannot add CSRF.
  const privateProductAudio = path => /^\/montara\/(?:master\/[a-f0-9]{12}\/result|music\/file\/[a-f0-9]{64})$/.test(path);
  const privateMixMedia = path => /^\/montara\/mix\/[a-f0-9]{12}\/(?:result|track\/[^/]+|fx\/(?:delay|reverb)\/[^/]+)$/.test(path);

  // The original Chema song picker sets HTMLAudioElement.src, which cannot
  // attach the private Owner CSRF header. Resolve reviewed private audio into
  // a bounded browser-local blob; never expose the source path without Owner.
  if (typeof HTMLAudioElement !== 'undefined' &&
      typeof HTMLMediaElement !== 'undefined') {
    const descriptor=Object.getOwnPropertyDescriptor(
      HTMLMediaElement.prototype,'src');
    if (descriptor?.get && descriptor?.set) {
      const pending=new WeakMap();
      Object.defineProperty(HTMLAudioElement.prototype,'src',{
        configurable:true,enumerable:descriptor.enumerable,
        get(){return pending.get(this)?.original || descriptor.get.call(this);},
        set(value) {
          const original=String(value);
          const selected=route(original,'GET');
          if (!selected || selected.kind!=='worker' ||
              !privateProductAudio(new URL(original,location.href).pathname) &&
              !privateMixMedia(new URL(original,location.href).pathname) &&
              !selected.path.startsWith(nativePrefix+'montara/audio?') &&
              !/^\/urano\/v1\/native\/rpc\/montara\/session\/[a-f0-9]{12}\/listen(?:\?|$)/.test(selected.path)) {
            pending.delete(this);
            return descriptor.set.call(this,value);
          }
          const task={original};
          pending.set(this,task);
          // No src attribute means loading/empty; src='' produces a native
          // media error before the authenticated blob has arrived.
          this.pause?.();this.removeAttribute('src');this.load?.();
          reviewBlob(original).then(url=>{
            if (pending.get(this)!==task) return;
            descriptor.set.call(this,url);
            this.load();
          }).catch(()=>{
            if (pending.get(this)===task)this.dispatchEvent(new Event('error'));
          });
        }
      });
    }
  }

  // new Audio(url) initializes src inside the native constructor, which may
  // bypass the JS prototype setter above. Route that constructor form through
  // the exact same CSRF-protected src assignment; all other Audio usage stays
  // native. Returning an HTMLAudioElement preserves play/pause/seek behavior.
  if (typeof window.Audio === 'function' &&
      typeof HTMLAudioElement !== 'undefined') {
    const NativeAudio = window.Audio;
    function PrivateOwnerAudio(src) {
      const audio = new NativeAudio();
      if (src !== undefined && src !== null) audio.src = String(src);
      return audio;
    }
    PrivateOwnerAudio.prototype = NativeAudio.prototype;
    Object.setPrototypeOf(PrivateOwnerAudio, NativeAudio);
    window.Audio = PrivateOwnerAudio;
  }

  // The private gateway bounds each response to 128 MiB. Read final MP4s
  // in validated 8 MiB ranges instead of requesting the entire file at once.
  window.montaraReadRender = async (url, active=()=>true) => {
    const target=new URL(url,location.href);
    if(target.origin!==location.origin || target.pathname!=='/api/v1/wizard/result' || route(target.href,'GET')?.kind!=='worker')
      throw new Error('Invalid private render address');
    const block=8*1024*1024, maximum=2*1024*1024*1024;
    let size=null, offset=0;const parts=[];
    while(active()){
      const response=await window.fetch(target.href,{cache:'no-store',headers:{Range:`bytes=${offset}-${offset+block-1}`}});
      if(response.status!==206)throw new Error('Private video range unavailable: '+response.status);
      const match=/^bytes (\d+)-(\d+)\/(\d+)$/.exec(response.headers.get('Content-Range')||'');
      if(!match || +match[1]!==offset || +match[2]<offset || +match[2]>=offset+block ||
        +match[3]>maximum || +match[2]>=+match[3] || (size!==null && size!==+match[3]) ||
        !/^video\/mp4(?:;|$)/i.test(response.headers.get('Content-Type')||''))
        throw new Error('Invalid private video range');
      size=+match[3];
      const part=await response.blob();
      if(part.size!==+match[2]-offset+1)throw new Error('Incomplete private video range');
      parts.push(part);offset+=part.size;
      if(offset===size)return new Blob(parts,{type:'video/mp4'});
    }
    throw new Error('Video download cancelled');
  };

  // Full-session audio/result links have no way to attach CSRF. Resolve each
  // download through the same verified Owner bridge, bounded like previews.
  if (typeof document.addEventListener === 'function') {
    document.addEventListener('click', event => {
      const anchor = event.target?.closest?.('a[href]');
      if (!anchor) return;
      const original = anchor.getAttribute('href') || '';
      const renderResult = new URL(original,location.href);
      const isRender = renderResult.origin===location.origin && renderResult.pathname==='/api/v1/wizard/result';
      const isMix = renderResult.origin===location.origin && /^\/montara\/mix\/[a-f0-9]{12}\/result$/.test(renderResult.pathname);
      const isProduct = renderResult.origin===location.origin && (privateProductAudio(renderResult.pathname) || /^\/montara\/push\/packs\/[a-f0-9]{32}\/reels\/[1-4]\/file$/.test(renderResult.pathname));
      if (!isProduct && !isRender && !isMix && !/^\/montara\/session\/[a-f0-9]{12}\/(?:results\.zip|result\/[1-9][0-9]{0,3}(?:\?download=1)?)$/.test(original))
        return;
      const selected = route(original, 'GET');
      if (!selected || selected.kind !== 'worker') return;
      event.preventDefault();
      (async () => {
        let blob;
        if(isRender)blob=await window.montaraReadRender(original);
        else {
          const response = await window.fetch(original);
          if (!response.ok) throw new Error('Private session download unavailable');
          const max = 128 * 1024 * 1024;
          if (Number(response.headers.get('Content-Length') || 0) > max)
            throw new Error('Session download exceeds private media limit');
          blob = await response.blob();
          if (blob.size > max) throw new Error('Session download exceeds private media limit');
        }
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = isProduct ? (anchor.download || (renderResult.pathname.includes('/reels/')?'Montara-reel.mp4':'Montara-master.mp3')) : isMix ? (renderResult.searchParams.get('download_name') || anchor.download || 'Montara-mix.mp3') : isRender ? (renderResult.searchParams.get('download_name') || 'Montara-reel.mp4') : original.includes('results.zip') ? 'Montara-session.zip' : 'Montara-song.mp3';
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      })().catch(err => {
        console.error('Montara private download:', err.message);
        window.alert?.('The download could not be completed. Please retry; the project remains available.');
      });
    });
  }

  // Chema also uses XHR for imported media. Keep the original XHR event
  // semantics; no replacement uploader or form is created here.
  if (typeof XMLHttpRequest !== 'undefined') {
    const open = XMLHttpRequest.prototype.open;
    const send = XMLHttpRequest.prototype.send;
    const abort = XMLHttpRequest.prototype.abort;
    const selection = new WeakMap();
    XMLHttpRequest.prototype.open = function(method, url, ...other) {
      const nativeMethod = String(method).toUpperCase();
      const target = route(url,nativeMethod);
      const asynchronous = other[0] !== false;
      if (target && (!asynchronous || target.kind === 'blocked' ||
                     target.kind === 'metadata')) {
        throw new Error('Original Montara operation not enabled in this private beta');
      }
      selection.set(this, {target, method:nativeMethod, cancelled:false});
      return open.call(this, nativeMethod,
                       target?.kind === 'worker' ? target.path : url, ...other);
    };
    XMLHttpRequest.prototype.send = function(body) {
      const current = selection.get(this);
      if (!current?.target) return send.call(this,body);
      Promise.all([token(),ensure()]).then(([csrf]) => {
        if (current.cancelled) return;
        this.setRequestHeader('X-Urano-CSRF', csrf);
        if (generation)
          this.setRequestHeader('X-Montara-Engine-Generation',String(generation));
        send.call(this,body);
      }).catch(() => {
        if (!current.cancelled) abort.call(this);
      });
    };
    XMLHttpRequest.prototype.abort = function() {
      const current = selection.get(this);
      if (current) current.cancelled = true;
      return abort.call(this);
    };
  }
})();
