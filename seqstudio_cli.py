# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""MantiCora command-line pipelines; inputs and results remain local."""
import argparse,json
from pathlib import Path
from Bio import SeqIO
from engines_api import Runner

def main(argv=None):
 p=argparse.ArgumentParser(description='MantiCora: MAFFT / IQ-TREE / MrBayes')
 p.add_argument('analysis',choices=['align','ml','mrbayes','model']);p.add_argument('--input',required=True);p.add_argument('--output',required=True);p.add_argument('--align-first',action='store_true');p.add_argument('--strategy',choices=['auto','L-INS-i','G-INS-i','FFT-NS-2'],default='auto');p.add_argument('--threads',type=int,default=2);p.add_argument('--generations',type=int,default=1000000);p.add_argument('--bootstrap',type=int,default=1000);p.add_argument('--criterion',choices=['BIC','AIC','AICc'],default='BIC');p.add_argument('--burnin',type=float,default=.25);p.add_argument('--seed',type=int,default=1729);args=p.parse_args(argv)
 output=Path(args.output)
 if output.exists() and any(output.iterdir()):p.error('Use uma pasta de saída nova ou vazia.')
 if args.threads<1 or args.generations<1000 or not 0<=args.burnin<1:p.error('Revise CPUs, gerações e burn-in.')
 output.mkdir(parents=True,exist_ok=True);runner=Runner(output,lambda x:print(x,end=''));records=list(SeqIO.parse(args.input,'fasta'))
 try:
  if args.analysis=='align' or args.align_first:records=runner.mafft(records,args.strategy,args.threads)
  if args.analysis=='align':result={'kind':'alignment','path':str(runner.folder/'alignment.fasta')}
  else:result=runner.phylogeny(records,{'ml':'ML','mrbayes':'MrBayes','model':'ModelFinder'}[args.analysis],args.criterion,args.threads,args.bootstrap,args.generations,args.burnin,args.seed)
  if args.analysis!='align':result['kind']='report' if args.analysis=='model' else 'tree'
  result['folder']=str(runner.folder);(output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');(output/'parameters.json').write_text(json.dumps(vars(args),indent=2),encoding='utf-8');return 0
 except Exception as e:
  (output/'error.txt').write_text(str(e),encoding='utf-8');print(str(e));return 1
if __name__=='__main__':raise SystemExit(main())
