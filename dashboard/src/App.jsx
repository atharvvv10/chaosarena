import { useCallback, useEffect, useRef, useState } from 'react'
import { demoMode, getHealth, getLabStatus, getLastGate, getHistory, getHistoryDetail, getReport, getRlPolicy, getEvidence, getAiReasoning, evaluate, pairedRecoveryTrialsUrl } from './api'
import { BattleForm, DecisionHistory, decisionTime, DETECTOR_PROFILES, Glyph, Header, Overview, Panel, SECTION_IDS, SectionHeading } from './Workspace.jsx'

const DETECTOR_LABELS={rule_based_3sigma:'Rule-based 3sigma',isolation_forest_only:'Isolation forest only',defender_forest_plus_deviation:'Defender: forest + deviation'}
const DEFAULT_FORM = {
  attack: 'network-latency', target: 'payment-service', duration: 30, settle: 45,
  threshold: 70, maxRecoverySeconds: '', version: 'release-candidate', aiEnabled: false, detector: 'default',
}
const REQUESTS = [
  ['health', getHealth], ['lab', getLabStatus], ['evidence', getEvidence],
  ['last', getLastGate], ['history', getHistory], ['report', getReport],
  ['policy', getRlPolicy], ['ai', getAiReasoning],
]
const fmt=(v,unit='')=>v===null||v===undefined||v===''||!Number.isFinite(Number(v))?'Not measured':`${Number(v).toFixed(1)}${unit}`
const show=(v,fallback='Not available')=>v===null||v===undefined||v===''?fallback:String(v)
const grade=n=>n>=90?'A':n>=80?'B':n>=70?'C':n>=50?'D':'F'
const describe=v=>v==null?'Not recorded':typeof v==='string'?v:Array.isArray(v)?v.map(describe).join(', '):typeof v==='object'?Object.entries(v).map(([k,val])=>`${k}: ${describe(val)}`).join(' · '):String(v)
const hasNumber=n=>typeof n==='number'&&Number.isFinite(n)
function diagnosisSummary(value){
  if(!value)return 'No diagnosis recorded.';
  if(typeof value==='string')return value;
  const category=show(value.category??value.diagnosis_category,'Unclassified');
  const service=show(value.service??value.requested_service,'service not recorded');
  const confidence=hasNumber(value.confidence)?` · ${Math.round(value.confidence*100)}% confidence`:'';
  const signals=Array.isArray(value.evidence)?` · ${value.evidence.length} signals`:'';
  return `${category} · ${service}${confidence}${signals}`;
}
function diagnosisJson(value){
  if(!value)return 'No diagnosis recorded.';
  return typeof value==='string'?value:JSON.stringify(value,null,2);
}
function Timeline({battle}){
  if(!battle)return <div className="state">No battle evidence is available. Start the gate API to inspect a recorded experiment.</div>;
  const objects=battle.chaos_objects_left??battle.chaos_objects_remaining??battle.objects_left;
  const diagnosis=battle.diagnosis??battle.diagnosis_category;
  const action=battle.action_taken??{};
  const actionService=action.service??battle.requested_service;
  const actionDesc=`${show(action.action??battle.requested_action??battle.action,'Not recorded')}${actionService?' · '+actionService:''}${action.status?' · '+action.status:''}`;
  const events=[
    ['T+0 s','Fault launched',`${show(battle.attack,'Fault')} on ${show(battle.target,'target')}`,'red'],
    [hasNumber(battle.detection_seconds)?`T+${fmt(battle.detection_seconds,' s')}`:'Unmeasured',battle.detected===false?'Fault missed':'Anomaly detection',battle.detected===true?'Detection reported by Defender':'No detection recorded',''],
    ['','Symptom identified',<div className="diagnosis-block"><div className="diagnosis-summary">{diagnosisSummary(diagnosis)}</div><details className="diagnostic-details"><summary>Full diagnosis</summary><pre>{diagnosisJson(diagnosis)}</pre></details></div>,''],
    ['','Repair requested',actionDesc,''],
    [hasNumber(battle.recovery_seconds)?`T+${fmt(battle.recovery_seconds,' s')}`:'Unmeasured','Recovery',battle.recovered===false?'Recovery not observed':battle.recovered===true?'Normal metrics confirmed':'Recovery status not recorded',battle.recovered===true?'green':''],
    ['Status','Cleanup',`${battle.cleanup_ok===true?'Verified':battle.cleanup_ok===false?'Failed':'Not recorded'} · objects left: ${describe(objects)}`,battle.cleanup_ok===true?'green':battle.cleanup_ok===false?'red':'']
  ];
  return <div className="timeline">{events.map(([time,title,description,tone],i)=><div className="event" key={i}><div className={`time ${time.startsWith('T+')?'measured':''}`}>{time}</div><div className={`pin ${tone}`}/><div><b>{title}</b>{typeof description==='string'?<p>{description}</p>:description}</div></div>)}</div>;
}
function GateChecks({decision}){
  const checks = decision?.checks;
  const reasons = decision?.reasons;
  if (checks?.length) {
    return checks.map(({name, passed, detail}) => <div className="check" key={name}>
      <span className={passed ? 'promote-text' : 'block-text'}>{passed ? 'PASS' : 'FAIL'}</span>
      <div><strong>{name}</strong><div>{detail}</div></div>
    </div>);
  }
  if (!reasons?.length) return <div className="state">No decision reasons recorded.</div>;
  return <>
    <p className="recovery-note">Reasons recorded under the historical gate policy.</p>
    {reasons.map((reason, index) => <div className="check" key={index}><span>•</span><div>{describe(reason)}</div></div>)}
  </>;
}

function Gate({result}){
  const score=result?.score?.score??result?.decision?.score;
  const verdict=result?.decision?.verdict;
  const g=result?.score?.grade??result?.decision?.grade??(hasNumber(score)?grade(score):null);
  const deductions=result?.score?.deductions;
  const tone=verdict==='BLOCK'?'block':verdict==='PROMOTE'?'promote':'pending';
  return <div className="gategrid"><Panel title="Release gate" subtitle="EVALUATION RESULT"><div className="gatebody">
    <div className={`gateverdict ${tone}`}>
      <div className="gateicon">{verdict==='PROMOTE'?'✓':verdict==='BLOCK'?'×':'·'}</div>
      <div className="gatemain"><h3>{show(verdict,'PENDING')}</h3><p>{verdict ? (result.decision.checks?.length ? 'Release decision recorded' : 'Historical release decision') : 'Waiting for gate evidence'}</p></div>
      <div className="decision-pair">
        <div><span>SCORE</span><strong>{hasNumber(score)?score:'—'}</strong></div>
        <div><span>GRADE</span><strong>{show(g,'—')}</strong></div>
      </div>
    </div>
    <div className="scoreline"><span style={{width:hasNumber(score)?`${Math.max(0,Math.min(100,score))}%`:'0%',background:tone==='block'?'var(--red)':tone==='promote'?'var(--green)':'var(--dim)'}}/></div>
    <div className="gatevalues">
      <div><div className="overline">THRESHOLD</div><strong>{show(result?.decision?.threshold,'—')}</strong></div>
      <div><div className="overline">DEDUCTIONS</div><strong>{Array.isArray(deductions)?deductions.length:'—'}</strong></div>
      <div><div className="overline">RECOVERY</div><strong>{result?.battle?.recovered===true?'Yes':result?.battle?.recovered===false?'No':'—'}</strong></div>
    </div>
    {result?.decision?.max_recovery_seconds != null && <p className="recovery-note">Recovery limit {result.decision.max_recovery_seconds}s</p>}
    {result?.decision?.detector_profile && <p className="recovery-note">Detector · {DETECTOR_PROFILES[result.decision.detector_profile]}</p>}
  </div></Panel><Panel title="Gate reasoning" subtitle="AUDIT TRAIL"><div className="checks"><GateChecks decision={result?.decision}/>{Array.isArray(deductions)&&deductions.length>0&&<><div className="overline">PENALTIES</div>{deductions.map((d,i)=><div className="check" key={i}><span className="block-text">−</span><div>{describe(d)}</div></div>)}</>}</div></Panel></div>
}
function inlineText(text){return String(text).split('`').map((part,i)=>i%2?<code key={i}>{part}</code>:part)}
function renderList(items,key){
  const root=[];const stack=[{indent:-1,children:root}];
  for(const item of items){
    while(stack.length>1&&item.indent<=stack[stack.length-1].indent)stack.pop();
    const node={content:item.content,children:[]};
    stack[stack.length-1].children.push(node);
    stack.push({indent:item.indent,children:node.children});
  }
  const render=(nodes,path)=><ul key={path}>{nodes.map((node,i)=><li key={`${path}-${i}`}>{inlineText(node.content)}{node.children.length?render(node.children,`${path}-${i}`):null}</li>)}</ul>;
  return render(root,key);
}
function ReportView({text}){
  if(!text)return <p className="state">No incident report recorded.</p>;
  const lines=String(text).split('\n');
  const blocks=[];
  let list=[];
  const flush=()=>{if(list.length){blocks.push(renderList(list,`list-${blocks.length}`));list=[]}};
  for(const raw of lines){
    const line=raw.trim();
    if(!line){flush();continue}
    if(line.startsWith('# ')){flush();blocks.push(<h3 key={blocks.length}>{inlineText(line.slice(2))}</h3>);continue}
    const heading=line.match(/^\*\*(.+)\*\*$/)||line.match(/^\d+\.\s+(.+)$/);
    if(heading){flush();blocks.push(<h4 key={blocks.length}>{inlineText(heading[1])}</h4>);continue}
    const item=raw.match(/^(\s*)-\s+(.*)$/);
    if(item){list.push({indent:item[1].length,content:item[2]});continue}
    flush();blocks.push(<p key={blocks.length}>{inlineText(line)}</p>);
  }
  flush();
  return <div className="report">{blocks}</div>;
}
function reportSummary(text){if(!text)return 'No incident report recorded.';const lines=String(text).split('\n');const idx=lines.findIndex(line=>/^\d+\.\s*Summary$/i.test(line.trim()));if(idx>=0){for(let i=idx+1;i<lines.length;i++){const line=lines[i].trim();if(line)return line}}const fallback=lines.find(line=>{const t=line.trim();return t && !t.startsWith('#') && !/^\d+\./.test(t)});return fallback?fallback.trim():'No incident report recorded.'}
function PairedRecoveryResults({study}){
  if (!study) return null;
  const count = study.pairs.length;
  const countLabel = `${count} paired ${count === 1 ? 'run' : 'runs'}`;
  const longest = Math.max(1, ...study.pairs.flatMap(pair => [pair.defender_enabled_seconds, pair.observe_only_seconds]));
  return <Panel title="Paired recovery results" className="paired-recovery-panel" subtitle={`${DETECTOR_PROFILES[study.detector]} · ${countLabel}`}>
    <div className="cardbody paired-recovery">
      <p className="recovery-note">Recorded CPU stress on order-service in one local Kind lab.</p>
      {count ? <div className="tablewrap">
        <table className="compact-table paired-recovery-table">
          <thead><tr>
            <th scope="col">Pair</th>
            <th scope="col" className="n">Defender enabled</th>
            <th scope="col" className="n">Observe-only</th>
            <th scope="col" className="n">Time saved</th>
          </tr></thead>
          <tbody>{study.pairs.map(pair => <tr key={pair.trial}>
            <th scope="row">{pair.trial}</th>
            <td className="n">
              {fmt(pair.defender_enabled_seconds,' s')}
              <span className="paired-track" aria-hidden="true"><i style={{width: `${100 * pair.defender_enabled_seconds / longest}%`}} /></span>
            </td>
            <td className="n">
              {fmt(pair.observe_only_seconds,' s')}
              <span className="paired-track observe" aria-hidden="true"><i style={{width: `${100 * pair.observe_only_seconds / longest}%`}} /></span>
            </td>
            <td className={pair.seconds_saved > 0 ? 'n promote-text' : 'n'}>{fmt(pair.seconds_saved,' s')}</td>
          </tr>)}</tbody>
        </table>
      </div> : <p className="recovery-note">No pairs had confirmed recovery and clean teardown in both runs.</p>}
      {count > 0 && count < study.total_pairs && <p className="recovery-note">{count} of {study.total_pairs} recorded pairs qualified for comparison.</p>}
      <a className="btnsub" href={pairedRecoveryTrialsUrl} download={demoMode ? 'paired-recovery-trials.jsonl' : undefined}>Download raw trial records</a>
    </div>
  </Panel>;
}

function RecoveryStudy({summary}){
  const enabled = summary?.configurations?.['defender-enabled'];
  const observeOnly = summary?.configurations?.['observe-only'];
  const paired = summary?.paired_recovery_delta_seconds;
  const holdout = summary?.holdout_normal;
  const p = paired?.sign_test_all_pairs?.two_sided_p;
  if (!enabled || !observeOnly || !paired) return <div className="state">No paired recovery study saved.</div>;
  return <div className="recovery-tracks">
    <div className="metric-row"><span>Defender enabled · median recovery</span><strong>{fmt(enabled.recovery_seconds?.median,'s')}</strong></div>
    <div className="metric-row"><span>Observe-only · median recovery</span><strong>{fmt(observeOnly.recovery_seconds?.median,'s')}</strong></div>
    <div className="metric-row"><span>Faults detected · enabled / observe-only</span><strong>{enabled.detected}/{enabled.terminal} · {observeOnly.detected}/{observeOnly.terminal}</strong></div>
    <div className="metric-row"><span>Pairs that recovered sooner with Defender</span><strong>{paired.positive_pairs}/{paired.count}</strong></div>
    {holdout?.valid > 0 && <div className="metric-row"><span>False alarms in one normal-load session</span><strong>{holdout.false_positives}/{holdout.valid}</strong></div>}
    <p className="recovery-note">{hasNumber(p) && <>Primary paired sign test p = {p.toFixed(3)}. </>}The recorded study was inconclusive about a recovery benefit.</p>
  </div>;
}

function MissedFaultReplay({replay}){
  if (!replay) return null;
  const decision = replay.decision;
  return <Panel title="Missed fault replay" subtitle="SAVED AUDIT EVIDENCE">
    <div className="cardbody">
      <div className="metric-row"><span>Recorded verdict</span><strong>{show(replay.recorded_verdict,'—')}</strong></div>
      <div className="metric-row"><span>Current gate verdict · {decision.score}/100</span><strong className={decision.promote ? 'promote-text' : 'block-text'}>{decision.verdict}</strong></div>
    </div>
    <div className="checks"><GateChecks decision={decision}/></div>
  </Panel>;
}
function Evidence({evidence,policy,loading}){
  const bad=evidence?.bad_release_experiment;
  const rl=evidence?.rl_benchmark;
  const detectors=evidence?.defender_benchmark?.detectors;
  const badEvidence=bad?.bad_release?.evidence;
  const rollbackEvidence=bad?.rollback?.evidence;
  const badScore=badEvidence?.score?.score;
  const rollbackScore=rollbackEvidence?.score?.score;
  const badVerdict=badEvidence?.decision?.verdict;
  const rollbackVerdict=rollbackEvidence?.decision?.verdict;
  const badGrade=badEvidence?.score?.grade;
  const rollbackGrade=rollbackEvidence?.score?.grade;
  const rate=n=>n===null||n===undefined?'—':`${Math.round(Number(n)*100)}%`;
  const shipped=detectors?.defender_forest_plus_deviation;
  const rule=detectors?.rule_based_3sigma;
  const iso=detectors?.isolation_forest_only;
  const isoText=iso?.recall===0?'isolation forest alone detects none':`isolation forest alone at ${rate(iso?.recall)} recall`;
  const ruleFpText=rule?.false_positives===1?'1 false positive':`${rule?.false_positives??'—'} false positives`;
  return <div className="evidence-groups">
    <PairedRecoveryResults study={evidence?.paired_recovery}/>
    <section className="evidence-group">
      <div className="evidence-group-head"><h3>Resilience comparisons</h3><p>Recorded verdicts, policy replay, and paired recovery measurements.</p></div>
      <div className="benchmark-grid">
        <Panel title="Bad release vs rollback" subtitle="RELEASE SAFETY"><div className="cardbody">
          {loading?<div className="state">Loading experiment evidence.</div>:bad?<>
            <p className="metric-group-label">Gate score · 0–100 points · higher is better</p>
            <div className="metric-row"><span>Bad release · {show(bad.bad_release?.version,'candidate')}</span><strong className="block-text">{show(badVerdict,'—')} · {show(badScore,'—')} / {show(badGrade,'—')}</strong></div>
            <div className="metric-row"><span>Rollback · {show(bad.rollback?.version,'rollback')}</span><strong className="promote-text">{show(rollbackVerdict,'—')} · {show(rollbackScore,'—')} / {show(rollbackGrade,'—')}</strong></div>
            <div className="metric-row"><span>Final anomaly / threshold</span><strong>{fmt(badEvidence?.battle?.final_score)} / {fmt(badEvidence?.battle?.defender_threshold)}</strong></div>
            <div className="metric-row"><span>Gate result</span><strong>{bad.result?.gate_caught_bad_release?'Gate caught bad release':'See decision record'}</strong></div>
            <p className="recovery-note">The gate blocked the bad release. The experiment script rolled back the release, and the gate promoted the rollback.</p>
          </>:<div className="state">No bad-release experiment saved.</div>}
        </div></Panel>
        <MissedFaultReplay replay={evidence?.missed_fault_replay}/>
        <Panel title="Recovery control" subtitle="EARLIER v1.1 STUDY"><div className="cardbody">
          <RecoveryStudy summary={evidence?.validation_summary}/>
        </div></Panel>
      </div>
    </section>
    <section className="evidence-group">
      <div className="evidence-group-head"><h3>Detector performance</h3><p>Offline seeded benchmark; detailed metrics remain available.</p></div>
      <Panel title="Detector comparison" subtitle="DEFENDER BENCHMARK"><div className="cardbody">
        <div className="detector-layout">
          <div className="detector-table">
            {loading?<div className="state">Loading detectors.</div>:detectors&&Object.keys(detectors).length?<div className="tablewrap"><table className="compact-table"><colgroup><col style={{width:'42%'}}/><col style={{width:'16%'}}/><col style={{width:'18%'}}/><col style={{width:'24%'}}/></colgroup><thead><tr><th>Detector</th><th className="n">Recall</th><th className="n">Precision</th><th className="n">False positives</th></tr></thead><tbody>{Object.entries(detectors).map(([name,data])=><tr key={name} className={name==='defender_forest_plus_deviation'?'self':''}><td>{DETECTOR_LABELS[name]||name}</td><td className="n">{data.recall!=null?rate(data.recall):'—'}</td><td className="n">{data.precision!=null?rate(data.precision):'—'}</td><td className="n">{data.false_positives??'—'}</td></tr>)}</tbody></table></div>:<div className="state">No detector benchmark available.</div>}
          </div>
          <div className="detector-notes">
            <div className="metric-row"><span>Normal samples</span><strong>{show(evidence?.defender_benchmark?.dataset?.normal,'—')}</strong></div>
            <div className="metric-row"><span>Fault injections</span><strong>{show(evidence?.defender_benchmark?.dataset?.attacks,'—')}</strong></div>
            <div className="metric-row"><span>Features / seed</span><strong>{show(evidence?.defender_benchmark?.dataset?.features,'—')} / {show(evidence?.defender_benchmark?.dataset?.seed,'—')}</strong></div>
            <p className="recovery-note">Offline seeded benchmark: shipped Defender at {rate(shipped?.recall)} recall and {rate(shipped?.precision)} precision with {shipped?.false_positives??'—'} false positives; rule-based 3sigma at {rate(rule?.recall)} recall with {ruleFpText}; {isoText}. Not a live battle.</p>
          </div>
        </div>
      </div></Panel>
    </section>
    <section className="evidence-group">
      <div className="evidence-group-head"><h3>Attacker learning</h3><p>Seeded simulator results and saved policy values.</p></div>
      <div className="benchmark-grid">
        <Panel title="Learned vs random" subtitle="ATTACKER BENCHMARK"><div className="cardbody">
          {loading?<div className="state">Loading benchmark.</div>:rl?<>
            <div className="metric-row"><span>Damage ratio</span><strong>{show(rl.damage_ratio,'—')}</strong></div>
            <div className="metric-row"><span>Resilience score delta</span><strong>{show(rl.score_delta,'—')}</strong></div>
            <div className="metric-row"><span>Learned / random reward</span><strong>{show(rl.learned?.avg_reward,'—')} / {show(rl.random?.avg_reward,'—')}</strong></div>
            <div className="metric-row"><span>Learned / random resilience</span><strong>{show(rl.learned?.avg_resilience_score,'—')} / {show(rl.random?.avg_resilience_score,'—')}</strong></div>
          </>:<div className="state">No RL benchmark available.</div>}
          <p className="recovery-note">Offline seeded simulator: the learned attacker does more damage than random. No statistical significance or live-cluster result is implied.</p>
        </div></Panel>
        <Panel title="RL attacker" subtitle="POLICY INSPECTION" className="rl-panel"><div className="cardbody">
          {loading?<div className="state">Loading policy.</div>:!policy?.available?<div className="state">No saved RL policy available.</div>:<>
            <div className="metric-row"><span>Exploration epsilon</span><strong>{show(policy.epsilon)}</strong></div>
            {Object.entries(policy.states||{}).map(([state,actions])=><div key={state} className="policy-state"><div className="overline">STATE · {state}</div>{Array.isArray(actions)&&actions.length?actions.map((a,i)=><div className="metric-row" key={i}><span>{describe(a.action)}</span><strong>Q {show(a.q)}</strong></div>):<div className="state">No actions recorded.</div>}</div>)}
          </>}
        </div></Panel>
      </div>
    </section>
  </div>
}
function AIReasoning({ai,loading}){
  const sourceLine=call=>`${show(call?.source,'offline')} · ${fmt(call?.latency_ms,' ms')}`;
  const recorded = ai?.recorded_run;
  const correction = ai?.defender_post?.category === 'resilience_failure'
    && recorded?.recovered === true && hasNumber(recorded.final_score) && hasNumber(recorded.threshold)
    && recorded.final_score <= recorded.threshold;
  return <div className="ai-grid">
    <Panel title="Attack idea" subtitle="GROQ ADVISORY" className="ai-panel"><div className="cardbody">
      {loading?<div className="state">Loading AI reasoning.</div>:!ai?.available?<div className="state">No live AI reasoning saved yet.</div>:<>
        <div className="metric-row"><span>Suggested fault</span><strong>{show(ai.attacker?.attack,'—')} @ {show(ai.attacker?.target,'—')}</strong></div>
        <div className="metric-row"><span>Source / latency</span><strong>{sourceLine(ai.attacker)}</strong></div>
        <p className="ai-rationale">{show(ai.attacker?.rationale,'No rationale recorded.')}</p>
        <p className="recovery-note">{show(ai.note,'Advisory only; the CLI allowlist owns the real fault.')}</p>
      </>}
    </div></Panel>
    <Panel title="Defence reading" subtitle="GEMINI ADVISORY" className="ai-panel"><div className="cardbody">
      {loading?<div className="state">Loading AI reasoning.</div>:!ai?.available?<div className="state">No live AI reasoning saved yet.</div>:<>
        <div className="metric-row"><span>Defender note</span><strong>{sourceLine(ai.defender_preflight)}</strong></div>
        <div className="metric-row"><span>Post-battle</span><strong>{sourceLine(ai.defender_post)}</strong></div>
        <div className="metric-row"><span>Finding</span><strong>{show(ai.defender_post?.category,'—')}</strong></div>
        {correction && <p className="ai-evidence-note"><strong>Recorded outcome</strong> · Recovery confirmed. The Gemini note misread the threshold. The final anomaly score of {recorded.final_score} was within the {recorded.threshold} recovery threshold.</p>}
        <p className="ai-rationale">{show(ai.defender_post?.rationale,show(ai.defender_preflight?.rationale,'No explanation recorded.'))}</p>
        <p className="recovery-note">{show(ai.defender_post?.recommended_action,'')}</p>
      </>}
    </div></Panel>
    <Panel title="Local + report" subtitle="NO CLUSTER CONTROL" className="ai-panel"><div className="cardbody">
      {loading?<div className="state">Loading AI reasoning.</div>:!ai?.available?<div className="state">No live AI reasoning saved yet.</div>:<>
        <div className="metric-row"><span>DQN top idea</span><strong>{show(ai.dqn?.result?.[0]?.action,'—')}</strong></div>
        <div className="metric-row"><span>Notes</span><strong>{ai?.source==='fresh-battle'?'FRESH BATTLE':ai?.source==='saved-validation'?'SAVED RUN':'—'}</strong></div>
        <div className="metric-row"><span>Report backend</span><strong>{show(ai.report?.backend,'—')} · {show(ai.report?.chars,'—')} chars</strong></div>
        <div className="metric-row"><span>Recorded verdict</span><strong>{show(ai.battle?.verdict,'—')} · {show(ai.battle?.score,'—')} / 100</strong></div>
        <div className="metric-row"><span>Detection</span><strong>{fmt(ai.battle?.detection_seconds,'s')}</strong></div>
        <p className="recovery-note">DQN, Groq and Gemini are advisory or reporting only. The real fault comes from the allowlisted CLI; no keys are shown.</p>
      </>}
    </div></Panel>
  </div>
}

function RunDetail({ decision, onClose }) {
  const dialog = useRef(null)
  const [result, setResult] = useState(null)
  const [status, setStatus] = useState(decision.detail_id ? 'loading' : 'unavailable')

  useEffect(() => {
    dialog.current.showModal()
    const controller = new AbortController()
    if (decision.detail_id) {
      getHistoryDetail(decision.detail_id, controller.signal).then(data => {
        if (controller.signal.aborted) return
        setResult(data)
        setStatus('ready')
      }).catch(error => {
        if (!controller.signal.aborted) setStatus(error.status === 404 ? 'unavailable' : 'error')
      })
    }
    return () => controller.abort()
  }, [decision.detail_id])

  const time = decisionTime(decision.evaluated_at)
  return <dialog ref={dialog} className="run-detail" aria-labelledby="run-detail-title" onClose={onClose}>
    <div className="run-detail-header">
      <div><p className="history-timestamp">Run details</p><h2 id="run-detail-title">{show(decision.version, 'Untitled release')}</h2></div>
      <button type="button" className="btnsub" autoFocus onClick={() => dialog.current.close()}>Close</button>
    </div>
    <div className="run-detail-body">
      <dl className="run-detail-metadata">
        <div><dt>Verdict</dt><dd className={decision.verdict === 'PROMOTE' ? 'promote-text' : 'block-text'}>{show(decision.verdict,'—')}</dd></div>
        <div><dt>Gate score</dt><dd>{hasNumber(decision.score) ? `${decision.score}/100` : '—'}</dd></div>
        <div><dt>Evaluated</dt><dd>{time ? <time dateTime={decision.evaluated_at}>{time}</time> : 'Not recorded'}</dd></div>
        <div><dt>Detector</dt><dd>{DETECTOR_PROFILES[decision.detector_profile] ?? 'Not recorded'}</dd></div>
        <div><dt>Fault</dt><dd>{show(decision.attack,'—')}</dd></div>
        <div><dt>Target</dt><dd>{show(decision.target,'—')}</dd></div>
      </dl>
      <Panel title="Gate reasoning">
        <div className="checks"><GateChecks decision={result?.decision ?? decision} /></div>
      </Panel>
      <Panel title="Recorded evidence">
        {result?.battle ? <Timeline battle={result.battle} /> : <p className="state" aria-live="polite">
          {status === 'loading' ? 'Loading run evidence…' : status === 'error' ? 'Could not load the saved run evidence.' : 'Detailed measurements were not retained for this run.'}
        </p>}
      </Panel>
    </div>
  </dialog>
}

function useActiveSection() {
  const [active, setActive] = useState('overview')
  useEffect(() => {
    function update() {
      const bottom = window.scrollY > 0 && window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2
      const visible = [...SECTION_IDS].reverse().find(id => document.getElementById(id)?.getBoundingClientRect().top <= 145)
      setActive(bottom ? 'history' : visible ?? 'overview')
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [])
  return active
}

export default function App() {
  const activeSection = useActiveSection()
  const [form, setForm] = useState(DEFAULT_FORM)
  const [data, setData] = useState({})
  const [errors, setErrors] = useState({})
  const [pending, setPending] = useState(true)
  const [running, setRunning] = useState(false)
  const [toast, setToast] = useState('')
  const [selectedDecision, setSelectedDecision] = useState(null)
  const timer = useRef(null)
  const refreshGeneration = useRef(0)

  const notify = useCallback(message => {
    setToast(message)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setToast(''), 4200)
  }, [])

  const refresh = useCallback(async (silent = false) => {
    const generation = ++refreshGeneration.current
    if (!silent) setPending(true)
    await Promise.all(REQUESTS.map(async ([key, request]) => {
      try {
        const payload = await request()
        if (generation !== refreshGeneration.current) return
        setData(previous => ({ ...previous, [key]: payload }))
        setErrors(previous => ({ ...previous, [key]: null }))
      } catch (error) {
        if (generation !== refreshGeneration.current) return
        setErrors(previous => ({ ...previous, [key]: error.message || 'Request failed' }))
      }
    }))
    if (generation === refreshGeneration.current) setPending(false)
  }, [])

  useEffect(() => {
    refresh()
    const poll = setInterval(() => {
      if (!document.hidden && !demoMode) refresh(true)
    }, 15000)
    return () => {
      refreshGeneration.current += 1
      clearInterval(poll)
      clearTimeout(timer.current)
    }
  }, [refresh])

  const result = data.current ?? data.evidence?.last_battle ?? (data.last?.decision ? { decision: data.last.decision } : null)
  const battle = result?.battle
  const score = result?.score?.score ?? result?.decision?.score
  const verdict = result?.decision?.verdict
  const report = result?.report ?? (result === data.evidence?.last_battle ? data.report : null)
  const history = data.history?.decisions ?? []
  const runId = result?.decision?.run_id
  const ai = data.ai?.source === 'fresh-battle' && runId && data.ai.battle?.run_id !== runId ? null : data.ai
  const online = Boolean(data.health) && !errors.health
  const labReady = Boolean(data.lab?.ready) && !errors.lab
  const labMode = demoMode ? 'demo' : online
    ? labReady ? 'ready' : data.lab || errors.lab ? 'replay' : 'checking'
    : errors.health ? 'offline' : 'checking'

  async function run(event) {
    event.preventDefault()
    const version = form.version.trim()
    if (!version || running || !online || !labReady) return
    setRunning(true)
    notify('Experiment submitted. Waiting for the gate API.')
    try {
      const { aiEnabled, maxRecoverySeconds, ...battleForm } = form
      const result = await evaluate({
        ...battleForm,
        ai_enabled: aiEnabled,
        max_recovery_seconds: maxRecoverySeconds === '' ? null : Number(maxRecoverySeconds),
        version,
      })
      setData(previous => ({ ...previous, current: result }))
      const updated = await Promise.allSettled([getHistory(), getEvidence(), getAiReasoning()])
      const keys = ['history', 'evidence', 'ai']
      const changes = {}
      updated.forEach((request, index) => {
        if (request.status === 'fulfilled') changes[keys[index]] = request.value
      })
      setData(previous => ({ ...previous, ...changes }))
      const refreshedAi = changes.ai
      const notesFresh = refreshedAi?.source === 'fresh-battle' && refreshedAi.available
        && (!result.decision?.run_id || refreshedAi.battle?.run_id === result.decision.run_id)

      if (result.warnings?.length) notify(result.warnings[0])
      else if (!aiEnabled) notify('Gate evaluation completed.')
      else if (notesFresh) notify('Gate evaluation completed. Fresh AI notes loaded.')
      else notify('Gate evaluation completed. AI notes refresh failed.')
    } catch (error) {
      notify(`Battle could not run: ${error.message}`)
    } finally {
      setRunning(false)
    }
  }

  async function copyReport() {
    if (!report?.text) return
    try {
      await navigator.clipboard.writeText(report.text)
      notify('Incident report copied.')
    } catch {
      notify('Clipboard unavailable.')
    }
  }

  function downloadReport() {
    if (!report?.text) return
    const url = URL.createObjectURL(new Blob([report.text], { type: 'text/markdown' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'chaosarena-incident-report.md'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    notify('Incident report downloaded.')
  }

  const metrics = [
    { label: 'Release verdict', icon: 'shield', value: show(verdict, '—'), detail: verdict ? 'Gate decision' : 'Awaiting evidence', tone: verdict === 'PROMOTE' ? 'promote-text' : verdict === 'BLOCK' ? 'block-text' : '' },
    { label: 'Gate score', icon: 'score', value: hasNumber(score) ? `${score}/100` : '—', detail: hasNumber(score) ? `Grade ${result?.score?.grade ?? result?.decision?.grade ?? grade(score)}` : 'Awaiting evaluation' },
    { label: 'Detection', icon: 'pulse', value: hasNumber(battle?.detection_seconds) ? fmt(battle.detection_seconds, ' s') : '—', detail: battle?.detected === false ? 'Fault missed' : battle?.detected ? 'From fault launch' : 'Awaiting evidence' },
    { label: 'Recovery', icon: 'timer', value: hasNumber(battle?.recovery_seconds) ? fmt(battle.recovery_seconds, ' s') : '—', detail: battle?.cleanup_ok === true ? 'Cleanup verified' : battle?.cleanup_ok === false ? 'Cleanup failed' : 'Awaiting evidence' },
  ]

  return <div className="app">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <Header activeSection={activeSection} labMode={labMode} running={running} refreshing={pending} onRefresh={demoMode ? undefined : () => refresh()} />
    <main className="container" id="main-content">
      <Overview metrics={metrics} scenario={battle?.attack && battle?.target ? `${battle.attack} · ${battle.target}` : null} saved={!data.current} demo={demoMode} />

      <section className="section" id="battle">
        <SectionHeading title={demoMode ? 'Recorded experiment' : 'Battle workspace'} description={demoMode ? 'Review the test conditions and the evidence behind this release decision.' : 'Configure a fault and follow the evidence through the release gate.'}>
          {running ? 'Experiment running' : result?.decision?.version}
        </SectionHeading>
        <div className="section-stack">
          <div className="twocol">
            {demoMode ? <Panel title="Trial settings" subtitle="SAVED EVIDENCE">
              <dl className="cardbody">
                <div className="metric-row"><dt>Detector</dt><dd>{DETECTOR_PROFILES[result?.decision?.detector_profile] ?? 'Not recorded'}</dd></div>
                <div className="metric-row"><dt>Fault</dt><dd>{show(battle?.attack, 'Not recorded')}</dd></div>
                <div className="metric-row"><dt>Target</dt><dd>{show(battle?.target, 'Not recorded')}</dd></div>
                <div className="metric-row"><dt>Fault duration</dt><dd>{fmt(battle?.duration_seconds, ' s')}</dd></div>
                <div className="metric-row"><dt>Recorded</dt><dd>{decisionTime(result?.decision?.evaluated_at) ?? 'Not recorded'}</dd></div>
              </dl>
            </Panel> : <BattleForm form={form} setForm={setForm} onRun={run} running={running} labMode={labMode} />}
            <Panel title="Battle timeline" subtitle={data.current ? 'Latest experiment' : 'Recorded experiment'} className="timeline-panel">
              <Timeline battle={battle} />
            </Panel>
          </div>
          <Gate result={result} />
          <Panel title="Incident report" subtitle={report?.backend === 'template' ? 'Offline report' : undefined}>
            <div className="cardbody report-card">
              {report?.warning && <p className="note error">{report.warning}</p>}
              <p className="report-summary">{inlineText(reportSummary(report?.text))}</p>
              {report?.text && <div className="report-actions">
                <button className="btnsub" type="button" onClick={copyReport}><Glyph name="copy" size={17} />Copy report</button>
                <button className="btnsub" type="button" onClick={downloadReport}><Glyph name="download" size={17} />Download</button>
              </div>}
              {report?.text && <details className="report-disclosure">
                <summary>Show full incident report</summary>
                <div className="reportbody"><ReportView text={report.text} /></div>
              </details>}
            </div>
          </Panel>
        </div>
      </section>

      <section className="section" id="evidence">
        <SectionHeading title="Evidence" description="Compare recorded recovery runs, release decisions, and detector performance." />
        <Evidence evidence={data.evidence} policy={data.policy} loading={pending && !data.evidence} />
      </section>

      <section className="section" id="aireasoning">
        <SectionHeading title="AI Reasoning" description="Provider notes, local policy suggestions, and incident analysis.">
          {ai?.source === 'fresh-battle' ? 'Fresh battle notes' : ai?.available ? 'Saved advisory notes' : undefined}
        </SectionHeading>
        {ai?.recorded_run?.evaluated_at && <p className="ai-source-note">
          Provider notes from the <time dateTime={ai.recorded_run.evaluated_at}>{decisionTime(ai.recorded_run.evaluated_at)}</time> validation run. See <a href="#evidence">Evidence</a> for the paired recovery study.
        </p>}
        <AIReasoning ai={ai} loading={pending && !ai} />
      </section>

      <section className="section" id="history">
        <SectionHeading title="Decision history" description="Search releases and filter promotion or block decisions.">
          {data.history && `${history.length} ${history.length === 1 ? 'decision' : 'decisions'}`}
        </SectionHeading>
        <DecisionHistory items={history} loading={pending} error={errors.history ?? data.history?.warning} runId={runId} grade={grade} onOpen={setSelectedDecision} />
      </section>

      <footer className="footer">
        <span><Glyph name="brand" size={19} />ChaosArena</span>
        <span>Kind · Chaos Mesh · Prometheus</span>
      </footer>
    </main>
    {selectedDecision && <RunDetail decision={selectedDecision} onClose={() => setSelectedDecision(null)} />}
    {toast && <div className="toast" role="status">{toast}</div>}
  </div>
}
