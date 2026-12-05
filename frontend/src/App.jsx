import React, { useCallback, useEffect, useState } from 'react'

const PAGES = [
  '教索屏', '录点链', '回放轨', '急停栓', '围栏区', '关节态', '传感册',
  '录放热切', '教索核',
]
const LIST_MAP = {
  录点链: '录点链',
  回放轨: '回放轨',
  急停栓: '急停栓',
  围栏区: '围栏区',
  关节态: '关节态',
  传感册: '传感册',
  录放热切: '热切证',
  教索核: null,
  教索屏: null,
}

async function api(path, opts) {
  const r = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

function 回执文案(path, r) {
  if (!r || typeof r !== 'object') return String(r)
  if (r.ok === false) {
    const 细节 = r.理由 ? `：${r.理由}` : ''
    return `未成：${r.错码 || '未知原因'}${细节}`
  }
  if (path.includes('清场归零')) return `已清场。急停${r.急停 || '松'}，围栏 ${r.围栏 ?? '—'} 区开着。`
  if (path.includes('灌一撮录点')) {
    const rows = r.行 || []
    const list = rows.map((x) => `${x.点号}（序 ${x.序}）`).join('、')
    return `已灌录点 ${rows.length} 条${list ? '：' + list : '。'}`
  }
  if (path.includes('开录')) return `已开录点写窗。热切证 ${r.证号 || '—'}，臂 ${r.臂号 || '—'}，链 ${r.链号 || '—'}。`
  if (path.includes('关录')) return `已收写窗，回空。`
  if (path.includes('开回放')) return `已开回放。轨号 ${r.轨号 || '—'}，进度序 ${r.进度序 ?? '—'}，热切证 ${r.证号 || '—'}。`
  if (path.includes('扳急停')) return `急停已扳。打断回放轨 ${r.打断轨 ?? 0} 条。`
  if (path.includes('松急停')) return `急停已松。`
  if (path.includes('半截录点')) return r.半截脏 ? '已打半截录点脏标，教索核会未齐。' : '半截录点已执行。'
  if (path.includes('半写热切')) return `热切证砍半：${r.证号}，窗态 ${r.窗态}。未回空前禁再开分窗。`
  if (path.includes('回滚热切')) return `已回滚，${r.回空 ? '回空' : '未空'}${r.已滚 ? '' : '（本无窗）'}。`
  if (path.includes('分窗复测')) {
    if (!r.ok) return `未成：${r.错码 || '未知原因'}`
    return `分窗${r.分窗成 ? '成' : '未成'}，段徽${r.可绿 ? '可绿' : '未绿'}。录 ${r.录臂} 持 ${r.录窗证}，放 ${r.放臂} 持 ${r.放窗证}。`
  }
  return '操作完成。'
}

function 徽样(徽) {
  if (徽 === '半写未回空' || 徽 === '无证放' || 徽 === '录放同成') return 'bad'
  if (徽 === '写窗' || 徽 === '放窗') return 'ok'
  return ''
}

export default function App() {
  const [page, setPage] = useState('教索屏')
  const [概, set概] = useState(null)
  const [rows, setRows] = useState([])
  const [核, set核] = useState(null)
  const [热切证, set热切证] = useState(null)
  const [流水, set流水] = useState([])
  const [msg, setMsg] = useState('')

  const refresh = useCallback(async () => {
    const g = await api('/api/情概况')
    set概(g)
    if (page === '教索核') {
      set核(await api('/api/教索核'))
      setRows([])
      set热切证(null)
    } else if (page === '录放热切') {
      set热切证(await api('/api/热切证'))
      set流水(await api('/api/列表/热切流水'))
      setRows([])
      set核(null)
    } else if (LIST_MAP[page]) {
      setRows(await api('/api/列表/' + LIST_MAP[page]))
      set核(null)
      set热切证(null)
    } else {
      setRows([])
      set核(null)
      set热切证(null)
    }
  }, [page])

  useEffect(() => { refresh().catch((e) => setMsg(String(e))) }, [refresh])

  async function act(path, body) {
    setMsg('')
    try {
      const r = await api(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined })
      setMsg(回执文案(path, r))
      await refresh()
    } catch (e) {
      setMsg(`失败：${e.message || String(e)}`)
    }
  }

  async function 拉流水() {
    try {
      const r = await api('/api/热切流水')
      set流水(r.流水 || [])
      setMsg(`热切流水 ${r.条数} 条。`)
    } catch (e) {
      setMsg(`失败：${e.message || String(e)}`)
    }
  }

  const cols = rows[0] ? Object.keys(rows[0]) : []
  const 核臂 = 核?.热切臂 || []

  return (
    <div className="shell">
      <header className="hero">
        <div>
          <p className="eyebrow">机器人示教控制</p>
          <h1>教索</h1>
          <p className="lede">录点成链，回放受急停与围栏约束；录放热切同窗失败闭。</p>
        </div>
        <div className="stats">
          <div><b>{概?.录点活 ?? '—'}</b><span>录点活</span></div>
          <div><b>{概?.回放中 ?? '—'}</b><span>回放中</span></div>
          <div className={概?.急停态 === '扳' ? 'danger' : ''}><b>{概?.急停态 ?? '—'}</b><span>急停</span></div>
        </div>
      </header>

      <main className="panel">
        {page === '教索屏' && (
          <section>
            <h2>教索屏</h2>
            <div className="actions">
              <button onClick={() => act('/api/清场归零')}>清场归零</button>
              <button onClick={() => act('/api/灌一撮录点', { 条数: 3 })}>灌一撮录点</button>
              <button onClick={() => act('/api/开录')}>开录</button>
              <button onClick={() => act('/api/关录')}>关录</button>
              <button onClick={() => act('/api/开回放')}>开回放</button>
              <button className="warn" onClick={() => act('/api/扳急停')}>扳急停</button>
              <button onClick={() => act('/api/松急停')}>松急停</button>
              <button onClick={() => act('/api/半截录点')}>半截录点</button>
            </div>
            <p className="hint">录点链主写持写窗证，回放轨主写持放窗证；同窗即拒，错码「录放热切」。</p>
          </section>
        )}

        {page === '录放热切' && (
          <section>
            <h2>录放热切</h2>
            <div className="actions">
              <button onClick={() => act('/api/开录')}>开录</button>
              <button onClick={() => act('/api/关录')}>关录</button>
              <button onClick={() => act('/api/开回放')}>开回放</button>
              <button onClick={() => act('/api/半写热切')}>半写热切</button>
              <button onClick={() => act('/api/回滚热切')}>回滚热切</button>
              <button onClick={() => act('/api/分窗复测')}>分窗复测</button>
              <button onClick={() => act('/api/邻臂对照')}>邻臂对照</button>
              <button onClick={拉流水}>导出热切流水</button>
            </div>
            {热切证 && (
              <div className="热切窗">
                <p className={热切证.有证 ? 'ok' : ''}>
                  当前热切证：{热切证.有证 ? `有（${热切证.当前窗.证号}）` : '无'}
                </p>
                {热切证.当前窗 && (
                  <table>
                    <thead><tr><th>臂号</th><th>链号</th><th>轨号</th><th>窗态</th><th>证号</th></tr></thead>
                    <tbody>
                      <tr>
                        <td>{热切证.当前窗.臂号}</td>
                        <td>{热切证.当前窗.链号}</td>
                        <td>{热切证.当前窗.轨号 ?? '—'}</td>
                        <td>{热切证.当前窗.窗态}</td>
                        <td>{热切证.当前窗.证号}</td>
                      </tr>
                    </tbody>
                  </table>
                )}
                <div className="hint">热切号与臂号同屏：证号首段即前缀·臂号·窗态·微秒。</div>
              </div>
            )}
            {流水.length > 0 && (
              <h3>热切流水（{流水.length} 条）</h3>
            )}
            {流水.length > 0 && (
              <table>
                <thead>
                  <tr>{Object.keys(流水[0]).map((c) => <th key={c}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {流水.map((row, i) => (
                    <tr key={i}>
                      {Object.keys(流水[0]).map((c) => <td key={c}>{String(row[c])}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        )}

        {page === '教索核' && 核 && (
          <section>
            <h2>教索核</h2>
            <p className={核.核对位 === '通过' ? 'ok' : 'bad'}>核对位：{核.核对位}</p>
            <table>
              <tbody>
                {Object.entries(核).filter(([k]) => k !== '热切臂').map(([k, v]) => (
                  <tr key={k}><th>{k}</th><td>{String(v)}</td></tr>
                ))}
              </tbody>
            </table>
            <h3>热切核（臂号 / 热切证有无 / 链态 / 轨态）</h3>
            <table>
              <thead>
                <tr><th>臂号</th><th>链号</th><th>有证</th><th>证号</th><th>轨号</th><th>链态</th><th>轨态</th><th>段徽</th></tr>
              </thead>
              <tbody>
                {核臂.map((a) => (
                  <tr key={a.臂号}>
                    <td>{a.臂号}</td>
                    <td>{a.链号}</td>
                    <td>{a.有证 ? '有' : '无'}</td>
                    <td>{a.证号 ?? '—'}</td>
                    <td>{a.轨号 ?? '—'}</td>
                    <td>{a.链态}</td>
                    <td>{a.轨态}</td>
                    <td className={徽样(a.徽)}>{a.徽}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {LIST_MAP[page] && page !== '录放热切' && (
          <section>
            <h2>{page}</h2>
            <div className="actions">
              {page === '录点链' && <button onClick={() => act('/api/灌一撮录点', { 条数: 3 })}>灌一撮录点</button>}
              {page === '回放轨' && <button onClick={() => act('/api/开回放')}>开回放</button>}
              {page === '急停栓' && (
                <>
                  <button className="warn" onClick={() => act('/api/扳急停')}>扳急停</button>
                  <button onClick={() => act('/api/松急停')}>松急停</button>
                </>
              )}
            </div>
            <table>
              <thead>
                <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((row, i) => (
                  <tr key={i}>
                    {cols.map((c) => <td key={c}>{String(row[c])}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {msg && <p className="msg">{msg}</p>}
      </main>

      <nav className="dock">
        {PAGES.map((p) => (
          <button key={p} className={page === p ? 'on' : ''} onClick={() => setPage(p)}>{p}</button>
        ))}
      </nav>
    </div>
  )
}
