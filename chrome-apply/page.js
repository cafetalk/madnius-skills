// Replaces the bookmark bar with PLAN through chrome.bookmarks, so bookmark sync sees ordinary edits.
// Order of operations is the safety net: build the new tree, count it, and only then remove the old one.
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const log = (t, err) => { const d = document.createElement('div'); if (err) d.className = 'err'; d.textContent = t; $('log').appendChild(d); };
const count = n => (n.url ? 1 : 0) + (n.children || []).reduce((a, c) => a + count(c), 0);
const planCount = PLAN.bar.length + PLAN.folders.reduce((a, f) => a + f.items.length, 0);
const STAGE = '__atlas_new__';
let roots;

async function init() {
  const tree = await chrome.bookmarks.getTree(); roots = tree[0].children;
  const bar = roots.find(r => r.folderType === 'bookmarks-bar') || roots[0];
  const total = roots.reduce((a, r) => a + count(r), 0);
  $('now').innerHTML = roots.map(r => `${esc(r.title)}：<b class="n">${count(r)}</b> 条`).join('　') + `　合计 <b class="n">${total}</b> 条`;
  $('tree').innerHTML = PLAN.bar.map(i => `<div class="b">· ${esc(i.t)}</div>`).join('') +
    PLAN.folders.map(f => `<div class="f">▸ ${esc(f.path.replace(/\//g, ' / '))}（${f.items.length}）</div>` + f.items.map(i => `<div class="i">· ${esc(i.t)}</div>`).join('')).join('');
  const problems = [];
  if (!planCount || planCount > 400) problems.push(`保留清单是 ${planCount} 条，不在合理范围，已停用。`);
  // A plan made before the latest bookmarks were saved would delete them unarchived, so every URL in Chrome must be one the library knows.
  const flat = (n, path, out) => { for (const c of n.children || []) c.url ? out.push([path, c.title, c.url]) : flat(c, path ? path + '/' + c.title : c.title, out); return out; };
  const cur = roots.flatMap(r => flat(r, '', []).map(x => r === bar ? x : [r.title + '/' + x[0], x[1], x[2]]));
  const known = new Set(PLAN.known || []), stray = cur.filter(x => !known.has(x[2]));
  if (!PLAN.known) problems.push('这份方案是旧版生成的，让 Kai 重新生成一次。');
  else if (stray.length) problems.push(`Chrome 里有 ${stray.length} 条书签是上次同步之后新收藏的，档案里还没有（如「${stray[0][1].slice(0, 30)}」）。先让 Kai「更新书签」再来，否则它们会被直接删掉。`);
  const want = [...PLAN.bar.map(i => ['', i.t, i.u]), ...PLAN.folders.flatMap(f => f.items.map(i => [f.path, i.t, i.u]))];
  const same = JSON.stringify(cur) === JSON.stringify(want);
  const keepUrls = new Set(want.map(x => x[2])), gone = cur.filter(x => !keepUrls.has(x[2]));
  $('gone').innerHTML = gone.length ? gone.map(x => `<div class="i">· ${esc(x[1] || x[2])}</div>`).join('') : '<div class="i">没有要删的</div>';
  $('goneN').textContent = gone.length;
  if (bar.children.some(c => c.title === STAGE)) problems.push(`上次执行中断留下了临时文件夹 ${STAGE}，先在书签管理器里删掉它再来。`);
  $('warn').innerHTML = problems.length ? problems.map(esc).join('<br>') : same ? '书签栏已经和方案一致，不用执行。'
    : `现在 <b class="n">${total}</b> 条，整理后 <b class="n">${planCount}</b> 条，其中 <b class="n">${gone.length}</b> 条会从 Chrome 移走（档案里都有）。`;
  const blob = new Blob([JSON.stringify(tree)], {type: 'application/json'});
  $('bk').href = URL.createObjectURL(blob); $('bk').download = `chrome-bookmarks-${new Date().toISOString().slice(0, 10)}.json`; $('bk').textContent = '下载当前书签备份';
  $('go').disabled = problems.length > 0 || same;
}

async function run() {
  $('go').disabled = true;
  try {
    const bar = roots.find(r => r.folderType === 'bookmarks-bar') || roots[0];
    const old = roots.flatMap(r => (r.children || []).map(c => c.id));
    log(`旧的顶层节点 ${old.length} 个，开始建新结构…`);
    // Everything new goes under one temporary folder first, so a failure halfway leaves the old bar untouched and one folder to delete.
    const stage = await chrome.bookmarks.create({parentId: bar.id, title: STAGE});
    for (const i of PLAN.bar) await chrome.bookmarks.create({parentId: stage.id, title: i.t, url: i.u});
    const made = {'': stage.id};
    const ensure = async path => { if (made[path]) return made[path]; const k = path.lastIndexOf('/'), parent = await ensure(k < 0 ? '' : path.slice(0, k));
      return made[path] = (await chrome.bookmarks.create({parentId: parent, title: path.slice(k + 1)})).id; };
    for (const f of PLAN.folders) { const id = await ensure(f.path); for (const i of f.items) await chrome.bookmarks.create({parentId: id, title: i.t, url: i.u}); }
    const built = count((await chrome.bookmarks.getSubTree(stage.id))[0]);
    if (built !== planCount) throw new Error(`新结构建了 ${built} 条，应为 ${planCount} 条。旧书签没动，请删掉书签栏上的 ${STAGE} 后告诉 Kai。`);
    log(`新结构 ${built} 条，数量核对通过。开始删旧的…`);
    for (const id of old) await chrome.bookmarks.removeTree(id);
    for (const k of await chrome.bookmarks.getChildren(stage.id)) await chrome.bookmarks.move(k.id, {parentId: bar.id});
    await chrome.bookmarks.remove(stage.id);
    const after = (await chrome.bookmarks.getTree())[0].children.reduce((a, r) => a + count(r), 0);
    log(`完成。现在共 ${after} 条书签。${after === planCount ? '' : '（和清单数量不一致，请告诉 Kai）'}`, after !== planCount);
    log('告诉 Kai 一声，他来核对并更新档案页。下次整理时点工具栏上这个扩展的图标就能再打开这一页。');
  } catch (e) { log('出错，已停止：' + e.message, true); }
}
$('go').addEventListener('click', run);
init();
