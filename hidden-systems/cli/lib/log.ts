const c = (code: number) => (s: string) => (process.stdout.isTTY ? `\x1b[${code}m${s}\x1b[0m` : s);
export const green = c(32);
export const yellow = c(33);
export const red = c(31);
export const dim = c(2);
export const bold = c(1);

export const log = {
  info: (m: string) => console.log(m),
  ok: (m: string) => console.log(`${green('✓')} ${m}`),
  warn: (m: string) => console.log(`${yellow('!')} ${m}`),
  error: (m: string) => console.log(`${red('✗')} ${m}`),
  step: (m: string) => console.log(`\n${bold(m)}`),
};

export type Issue = {level: 'error' | 'warn'; message: string};

export class Issues {
  list: Issue[] = [];
  error(message: string) {
    this.list.push({level: 'error', message});
  }
  warn(message: string) {
    this.list.push({level: 'warn', message});
  }
  get errors() {
    return this.list.filter((i) => i.level === 'error');
  }
  get warnings() {
    return this.list.filter((i) => i.level === 'warn');
  }
  print(title: string) {
    log.step(title);
    if (this.list.length === 0) log.ok('Sorun yok');
    for (const i of this.list) (i.level === 'error' ? log.error : log.warn)(i.message);
  }
}

export class CliError extends Error {}
