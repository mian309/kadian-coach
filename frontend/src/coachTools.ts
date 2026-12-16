export function patchSelection(value:string, start:number, end:number, change:string):string|null {
  if(!Number.isInteger(start) || !Number.isInteger(end) || start<0 || end<=start || end>value.length ||
     !change.trim() || /[\r\n]/.test(change)) return null;
  const result=value.slice(0,start)+change+value.slice(end);
  return result.length<=800 ? result : null;
}

export function symbolSpans(text:string) {
  return Array.from(text.matchAll(/\\[a-zA-Z]+|[\s\S]/gu), match => ({
    text:match[0], start:match.index!, end:match.index!+match[0].length
  }));
}

export function fraction(good:number, total:number) {
  return total ? good+' / '+total : '暂无记录';
}

export function preferenceKey(owner:string, service:string) {
  return 'kadian.today.hidden:'+JSON.stringify([service,owner]);
}
