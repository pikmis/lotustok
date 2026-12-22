import base64
import binascii
import html
import json
import struct


def load(db):
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS announcement (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
        row = db.execute("SELECT data FROM announcement WHERE id = 1").fetchone()
    return json.loads(row[0]) if row else {}


def save(db, form):
    current = load(db)
    if form.get("action") == "hide":
        current["enabled"] = False
    else:
        picture = "" if form.get("remove") else current.get("image", "")
        if form.get("image"):
            picture = form["image"]
            try:
                data = base64.b64decode(picture, validate=True)
                w, h = struct.unpack(">II", data[16:24])
            except (ValueError, binascii.Error, struct.error):
                raise ValueError("Нужна картинка PNG")
            if (not data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                    or len(data) > 512 * 1024 or not (0 < w <= 1600 and 0 < h <= 1600)):
                raise ValueError("Нужен PNG до 512 КБ и 1600 × 1600")
        title = form.get("title", "").strip()[:60]
        if not title:
            raise ValueError("Введите заголовок")
        tags = [s.strip()[:18] for s in form.get("tags", "").split(",") if s.strip()][:3]
        current = dict(enabled=True, title=title, body=form.get("body", "").strip()[:240],
                       tags=tags, image=picture)
    with db:
        db.execute("INSERT OR REPLACE INTO announcement VALUES (1, ?)",
                   (json.dumps(current, ensure_ascii=False),))


def editor(page, current, message="", shell=None):
    esc = lambda key: html.escape(current.get(key, ""), quote=True)
    tags = html.escape(", ".join(current.get("tags", [])), quote=True)
    status = "Опубликовано" if current.get("enabled") else "Скрыто"
    active = " live" if current.get("enabled") else ""
    back = "" if shell else '<p><a href="/admin">← Админка</a></p>'
    body = f"""
        <style>
        .announce {{ max-width:1080px; margin:auto; }}
        .announce-head {{ display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; margin-bottom:22px; }}
        .announce-head h1 {{ font-size:clamp(23px,4vw,32px); margin:0; }}
        .announce-status {{ border-radius:99px; padding:6px 12px; background:var(--s-high,#303036); font-weight:600; }}
        .announce-status.live {{ background:#214139; color:#b6edcf; }}
        #announcement {{ display:grid; grid-template-columns:minmax(0,1.15fr) minmax(0,1fr); align-items:start; gap:20px; }}
        .announce-panel {{ padding:clamp(16px,3vw,26px); border:1px solid #938f9933; border-radius:24px; background:var(--s-cont,#242329); min-width:0; }}
        .announce-panel h2 {{ margin:0 0 16px; font-size:19px; color:inherit; }}
        .announce label {{ display:block; margin:0 0 16px; font-size:14px; font-weight:600; }}
        .announce input[type=text], .announce textarea {{ display:block; width:100%; margin-top:6px; padding:10px 12px; border:1px solid #938f9955; border-radius:12px; color:inherit; background:var(--s-high,#303036); font:inherit; font-weight:400; }}
        .announce textarea {{ min-height:104px; resize:vertical; }}
        .announce input[type=file] {{ display:block; margin-top:8px; max-width:100%; }}
        .announce input[type=checkbox] {{ width:auto; }}
        .announce-upload {{ border:1px dashed #938f9977; border-radius:14px; padding:14px; }}
        .announce-hint {{ color:var(--on-var,#cbc4d1); font-size:13px; font-weight:400; }}
        .announce-actions {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:20px; }}
        .announce-actions button {{ font:inherit; font-weight:650; border-radius:99px; padding:10px 16px; cursor:pointer; }}
        .announce-publish {{ background:var(--p,#d1bcff); color:var(--on-p,#29134f); border:1px solid transparent; }}
        .announce-hide {{ background:transparent; color:inherit; border:1px solid #938f9977; }}
        .announce-actions button:disabled {{ opacity:.48; cursor:default; }}
        .announce-phone {{ max-width:360px; margin:auto; border:1px solid #938f9955; border-radius:32px; padding:14px; background:var(--surf,#17151b); }}
        .announce-phone-title {{ padding:6px 8px 14px; font-size:17px; font-weight:650; }}
        #cover[hidden], #chips:empty, #copy:empty {{ display:none !important; }}
        #headline {{ display:block; line-height:1.15; overflow-wrap:anywhere; }}
        #chips span {{ min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
        @media (max-width:760px) {{ #announcement {{ grid-template-columns:1fr; }} }}
        </style>
        <section class="announce">
        {back}
        <div class="announce-head"><h1>Карточка объявления</h1><span class="announce-status{active}">{status}</span></div>
        <form method="post" id="announcement">
          <div class="announce-panel">
          <h2>Содержимое</h2>
          <label>Заголовок <input type="text" name="title" maxlength="60" value="{esc('title')}" placeholder="Например, зимнее обновление"></label>
          <label>Текст <textarea name="body" maxlength="240">{esc('body')}</textarea></label>
          <label>Теги <span class="announce-hint">· до трёх через запятую</span><input type="text" name="tags" value="{tags}" placeholder="Новости, обновление"></label>
          <label class="announce-upload">Обложка <span class="announce-hint">· PNG до 512 КБ</span><input id="picture" type="file" accept="image/png"></label>
          <input type="hidden" name="image">
          <label><input type="checkbox" name="remove"> Убрать текущую картинку</label>
          <p id="picture-error" class="announce-hint" role="status"></p>
          <div class="announce-actions">
            <button class="announce-publish" name="action" value="publish">Опубликовать</button>
            <button class="announce-hide" name="action" value="hide"{'' if active else ' disabled'}>Скрыть объявление</button>
          </div>
          </div>
          <aside class="announce-panel">
          <h2>Предпросмотр</h2>
          <div class="announce-phone">
          <div class="announce-phone-title">Настройки LotusTok</div>
          <div id="preview" style="box-sizing:border-box;max-width:380px;overflow:hidden;border-radius:40px;background:#42366f;color:white">
            <img id="cover" data-image="{esc('image')}" alt="" hidden style="display:block;width:100%;height:130px;object-fit:cover">
            <div style="padding:20px">
              <strong id="headline" style="font-size:26px"></strong>
              <div id="copy" style="margin-top:8px;white-space:pre-wrap;overflow-wrap:anywhere"></div>
              <div id="chips" style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px"></div>
            </div>
          </div>
          </div>
          <p class="announce-hint">На телефоне цвет и размеры зависят от темы и экрана.</p>
          </aside>
        </form>
        </section>
        <script>
        const form = document.getElementById('announcement');
        const cover = document.getElementById('cover');
        const picture = document.getElementById('picture');
        const field = name => form.elements.namedItem(name);
        const publish = form.querySelector('button[value=publish]');
        const error = document.getElementById('picture-error');
        let reading = false;
        const render = () => {{
          const image = field('image').value || (field('remove').checked ? '' : cover.dataset.image);
          cover.hidden = !image;
          if (image) cover.src = 'data:image/png;base64,' + image;
          else cover.removeAttribute('src');
          const title = field('title').value.trim();
          publish.disabled = reading || !title;
          document.getElementById('headline').textContent = title || 'Заголовок объявления';
          document.getElementById('copy').textContent = field('body').value;
          const chips = document.getElementById('chips');
          chips.replaceChildren();
          for (const tag of field('tags').value.split(',').map(s => s.trim()).filter(Boolean).slice(0, 3)) {{
            const chip = document.createElement('span');
            chip.style.cssText = 'background:#ffffff33;padding:3px 12px;border-radius:13px;font-size:13px';
            chip.textContent = tag.slice(0, 18);
            chips.append(chip);
          }}
        }};
        form.addEventListener('input', render);
        picture.addEventListener('change', () => {{
          const file = picture.files[0];
          field('image').value = '';
          error.textContent = '';
          reading = false;
          if (!file || file.size > 524288 || file.type !== 'image/png') {{
            if (file) error.textContent = 'Выберите PNG до 512 КБ';
            picture.value = '';
            render();
            return;
          }}
          const reader = new FileReader();
          reading = true;
          render();
          reader.onloadend = () => {{
            if (picture.files[0] === file) {{
              field('image').value = reader.result ? reader.result.split(',')[1] : '';
              reading = false;
              render();
            }}
          }};
          reader.readAsDataURL(file);
        }});
        render();
        </script>
    """
    if shell:
        body = shell("announcement", "Объявления", body, search=False)
    return page("Объявления", body, message)
