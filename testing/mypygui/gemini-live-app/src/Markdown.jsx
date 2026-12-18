import React from 'react';
function inline(text,key='i') {
 const rx=/(\*\*[^*]+\*\*|__[^_]+__|\*[^*\n]+\*|_[^_\n]+_|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g;
 return text.split(rx).filter(Boolean).map((s,i)=>{const k=`${key}-${i}`;if((s.startsWith('**')&&s.endsWith('**'))||(s.startsWith('__')&&s.endsWith('__')))return <strong key={k}>{s.slice(2,-2)}</strong>;if((s.startsWith('*')&&s.endsWith('*'))||(s.startsWith('_')&&s.endsWith('_')))return <em key={k}>{s.slice(1,-1)}</em>;if(s.startsWith('`')&&s.endsWith('`'))return <code key={k}>{s.slice(1,-1)}</code>;const m=s.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);if(m)return <a key={k} href={m[2]} target="_blank" rel="noreferrer">{m[1]}</a>;return s;});
}
export default function Markdown({text}) {
 const lines=String(text||'').replace(/\r/g,'').split('\n'),out=[];let para=[],items=[],code=null;
 const fp=()=>{if(para.length){out.push(<p key={`p${out.length}`}>{inline(para.join(' '),`p${out.length}`)}</p>);para=[];}};
 const fl=()=>{if(items.length){out.push(<ul key={`u${out.length}`}>{items.map((x,i)=><li key={i}>{inline(x,`l${out.length}-${i}`)}</li>)}</ul>);items=[];}};
 for(const line of lines){if(line.trim().startsWith('```')){fp();fl();if(code===null)code=[];else{out.push(<pre key={`c${out.length}`}><code>{code.join('\n')}</code></pre>);code=null;}continue;}if(code!==null){code.push(line);continue;}const h=line.match(/^\s{0,3}(#{1,6})\s+(.+)$/),b=line.match(/^\s*[-*+]\s+(.+)$/),n=line.match(/^\s*\d+[.)]\s+(.+)$/);if(h){fp();fl();const T=`h${h[1].length}`;out.push(<T key={`h${out.length}`}>{inline(h[2])}</T>);}else if(b||n){fp();items.push((b||n)[1]);}else if(!line.trim()){fp();fl();}else{fl();para.push(line.trim());}}
 fp();fl();if(code!==null)out.push(<pre key={`c${out.length}`}><code>{code.join('\n')}</code></pre>);return <div className="markdown-content">{out}</div>;
}
