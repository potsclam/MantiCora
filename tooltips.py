# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Small delayed tooltips for native Tk controls."""
import tkinter as tk
class Tooltip:
 def __init__(self,widget,text):
  self.widget=widget;self.text=text;self.timer=None;self.window=None
  widget.bind('<Enter>',self.schedule,add='+');widget.bind('<Leave>',self.hide,add='+');widget.bind('<ButtonPress>',self.hide,add='+');widget.bind('<Destroy>',self.hide,add='+')
 def schedule(self,event=None):
  self.hide();self.timer=self.widget.after(550,self.show)
 def show(self):
  self.timer=None
  if not self.widget.winfo_exists():return
  self.window=tk.Toplevel(self.widget);self.window.wm_overrideredirect(True);self.window.attributes('-topmost',True)
  label=tk.Label(self.window,text=self.text,justify='left',wraplength=300,bg='#fff8dc',fg='#293747',relief='solid',borderwidth=1,padx=9,pady=7,font=('Segoe UI',9));label.pack();self.window.update_idletasks()
  x=min(self.widget.winfo_pointerx()+12,self.window.winfo_screenwidth()-self.window.winfo_reqwidth()-8);y=min(self.widget.winfo_pointery()+18,self.window.winfo_screenheight()-self.window.winfo_reqheight()-8);self.window.geometry(f'+{max(0,x)}+{max(0,y)}')
 def hide(self,event=None):
  if self.timer:
   try:self.widget.after_cancel(self.timer)
   except tk.TclError:pass
   self.timer=None
  if self.window:
   try:self.window.destroy()
   except tk.TclError:pass
   self.window=None
TIPS={
 'Estratégia MAFFT':'Na dúvida, use auto. L-INS-i prioriza precisão em trechos semelhantes; G-INS-i é indicado para sequências semelhantes em toda a extensão. FFT-NS-2 é mais rápido.',
 'Análise':'ML: máxima verossimilhança pelo IQ-TREE. MrBayes: inferência Bayesiana. ModelFinder: compara modelos sem gerar a árvore final.',
 'Critério do modelo':'BIC, AIC e AICc equilibram ajuste e complexidade. Use BIC como ponto de partida; registre o critério no método do trabalho.',
 'Bootstrap ML (0 ou ≥1000)':'Avalia a estabilidade dos ramos. Use 1000 para começar. Zero desativa o cálculo; o suporte não é probabilidade de o ramo estar correto.',
 'Gerações MrBayes':'Duração da amostragem MCMC. Comece com 1.000.000 e confira os diagnósticos; mais gerações podem ser necessárias para convergir.',
 'Burn-in MrBayes (fração)':'Parte inicial descartada: 0,25 = 25%. Ajuste após verificar a estabilização das cadeias.',
 'CPUs':'Número de núcleos utilizados. Use 2 para manter o computador responsivo. Mais núcleos nem sempre aceleram análises pequenas; MrBayes incluído é serial.',
 'Montador':'Sanger interno: poucas leituras sobrepostas, sem indels. CAP3: executável externo. SPAdes/WSL: montagem NGS com ambiente Linux configurado.',
 'Sobreposição mínima (nt)':'Quantidade mínima de bases compartilhadas para unir leituras. Comece com 80. Valores menores podem unir regiões repetidas por engano.',
 'Identidade mínima (%)':'Semelhança exigida na sobreposição. Comece com 95%. Reduzir pode aceitar leituras ruidosas, mas aumenta o risco de uniões incorretas.',
 'FASTQ R1 (NGS, opcional)':'Arquivo de leituras NGS. Se vazio, serão usadas as leituras selecionadas que tenham qualidade Phred.',
 'FASTQ R2 (NGS, opcional)':'Segundo arquivo de uma biblioteca paired-end, na mesma ordem do R1. Deixe vazio para leituras single-end.',
 'Distribuição WSL':'Nome da distribuição Linux instalada no Windows, por exemplo Ubuntu. Não é o caminho de uma pasta.',
 'Executável Linux SPAdes':'Comando spades.py ou seu caminho dentro do Linux. Requer WSL e SPAdes instalados.',
 'Produto mínimo (bp)':'Menor tamanho desejado para o produto de PCR, incluindo os primers. Deve caber na sequência molde.',
 'Produto máximo (bp)':'Maior tamanho desejado para o produto. Use uma faixa que corresponda ao experimento.',
 'Tm alvo (°C)':'Temperatura de fusão desejada dos primers. 60 °C é um ponto de partida; não é automaticamente a temperatura de anelamento do experimento.',
 'Número de pares':'Quantidade máxima de pares candidatos retornados pelo Primer3. Use 5 para comparar alternativas.',
 'Códons de início':'Códons que iniciam a busca de ORFs. Exemplo: ATG. Separe alternativas por vírgulas; escolha conforme o código genético estudado.',
 'Códons de parada':'Códons que encerram uma ORF. No código padrão: TAA, TAG, TGA. Ajuste se estiver usando outro código.',
 'Comprimento mínimo (nt, inclui parada)':'Descarta ORFs menores que este valor. 90 nt corresponde a 30 códons incluindo a parada; ajuste ao objetivo.',
}
