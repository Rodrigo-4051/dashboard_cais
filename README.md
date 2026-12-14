# Dashboard de Simulação — Expedição Logística

Aplicação interativa em Streamlit para simular uma zona de expedição com vários cais, comparar cenários e analisar indicadores estatísticos através de 20 ou mais replicações.

## 1. Instalação (Windows 10/11)

Recomenda-se criar um ambiente virtual na pasta `dashboard_cais`:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 2. Executar

```powershell
python -m streamlit run app.py
```

O Streamlit abre a aplicação no navegador. Se não abrir automaticamente, aceder ao endereço local indicado no terminal (normalmente `http://localhost:8501`).

## 3. Utilização

1. Escolher um cenário predefinido ou personalizar cais, intervalo entre chegadas, duração média da operação e duração do turno.
2. Escolher D/D/c, M/D/c ou M/M/c.
3. Definir o número de replicações (20 por defeito) e a semente.
4. Carregar em **Executar simulação**.
5. Consultar KPIs, intervalos de confiança, séries temporais e distribuição das esperas. Cada gráfico tem a sua própria selecção de replicações e começa por apresentar a média de todas as replicações. Em cada gráfico é possível mudar para uma replicação individual, um grupo de replicações individuais ou a média de um grupo seleccionado.
6. Na secção **Exportação**, escolher uma replicação individual, todas as replicações, um grupo ou a média do grupo seleccionado. A selecção é aplicada aos três CSV.
7. Antes de descarregar, abrir as pré-visualizações das tabelas CSV. As unidades estão nos cabeçalhos das colunas, mantendo os valores numéricos sem texto adicional.
8. Guardar várias configurações na secção de comparação. Os cenários guardados permanecem disponíveis durante a sessão actual.

### Vistas dos gráficos

Cada gráfico tem controlos independentes e apresenta por defeito a **média de todas as replicações** para reduzir a sobreposição visual. As quatro vistas disponíveis são:

- **Média de todas as replicações:** agrega todas as execuções da simulação.
- **Uma replicação individual:** apresenta apenas a execução escolhida.
- **Grupo de replicações individuais:** apresenta cada execução seleccionada em separado; os pontos identificam a replicação e, quando aplicável, a viatura.
- **Média de um grupo de replicações:** calcula a média apenas das execuções seleccionadas.

Na evolução operacional, as séries são alinhadas numa grelha temporal de um minuto antes de calcular a média do número de viaturas em fila e dos cais ocupados. No histograma, as esperas exactamente iguais a 0 min (atendimento imediato) aparecem numa classe própria. As esperas positivas são agrupadas em intervalos fixos de 5 minutos — (0, 5], (5, 10], etc. — com a mesma origem e os mesmos limites para todas as replicações da simulação, mesmo quando se observa apenas uma replicação. A extensão do eixo horizontal é definida pelo maior tempo de espera registado em toda a simulação. Cada barra mostra a frequência média por intervalo nas vistas agregadas. No boxplot médio, os quartis e os extremos são calculados como médias dos resumos de cada replicação com registos de espera; não são observações individuais nem uma junção de todas as viaturas.

### Exportações

- **Dados individuais:** os três CSV incluem a coluna **Replicação** como primeira coluna, permitindo identificar imediatamente a execução de origem. Pode exportar uma replicação, todas ou qualquer subconjunto seleccionado.
- **Média do grupo:** os KPIs são resumidos através da média, desvio-padrão, mínimo e máximo dos indicadores entre as replicações escolhidas.
- **Viaturas e eventos na opção de média:** não existe correspondência linha a linha entre viaturas/eventos de execuções estocásticas diferentes. Por isso, estes ficheiros apresentam estatísticas calculadas primeiro em cada replicação e depois agregadas entre replicações, em vez de uma média artificial de registos sem correspondência.
- Para obter a média de todas as execuções, seleccionar **Média do grupo seleccionado** e marcar todas as replicações disponíveis.
- Cada ficheiro pode ser pré-visualizado no dashboard antes da descarga. Por defeito são mostradas até 150 linhas; quando existem mais registos, é possível pedir a apresentação da tabela completa. Os botões incluem informação contextual sobre o conteúdo.
- Os cabeçalhos identificam as unidades: viaturas, minutos, percentagens, viaturas por hora, ou número de cais, conforme o indicador. As células mantêm apenas os valores.

## 4. Definições metodológicas

- D/D/c: chegadas determinísticas e serviço determinístico.
- M/D/c: chegadas com intervalos exponenciais e serviço determinístico.
- M/M/c: chegadas e serviço com distribuições exponenciais.
- A fila média temporal é calculada como área sob a curva do número de viaturas em fila / duração do turno; a unidade é viaturas.
- A ocupação é apresentada em percentagem e integra o tempo em que cada cais esteve ocupado, incluindo operações ainda em curso no fim do turno.
- Os tempos de chegada, início/fim da carga, espera e eventos estão em minutos; a produtividade está em viaturas por hora.
- **Chegadas (viaturas):** número de viaturas que entram no sistema durante o turno.
- **Expedidos (viaturas):** viaturas que concluem a carga até ao fim do turno.
- **Retidos (viaturas):** viaturas que chegaram mas não concluíram a carga até ao fim do turno, incluindo as que ainda aguardam e as que continuam em operação. Assim, chegadas = expedidos + retidos.
- A espera média considera viaturas que iniciaram o serviço até ao fim do turno.
- Cada replicação utiliza uma semente distinta e reproduzível.

## 5. Limitações a declarar

O modelo assume uma única fila FIFO, cais equivalentes, chegadas e serviços independentes, sem prioridades, avarias, pausas, variabilidade por tipo de carga ou abandono da fila. A distribuição exponencial é uma hipótese de modelação e deve ser validada com dados reais antes de decisões operacionais definitivas. O sistema começa vazio e não inclui período de aquecimento, pois representa um turno operacional iniciado sem viaturas em espera.
