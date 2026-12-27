# Commerce Analytics — interface web

Interface HTML/CSS/JavaScript sem bibliotecas externas, destinada à API FastAPI do projeto Commerce Analytics.

## Instalação

Extraia o pacote na raiz do repositório. A estrutura deve ser:

```text
commerce_analytics/
  api/
    main.py
  commerce_transform/
  reporting/
  frontend/
    index.html
    styles.css
    dashboard.js
    README.md
```

Em `api/main.py`, acrescente os imports (se ainda não existirem):

```python
from pathlib import Path
from fastapi.staticfiles import StaticFiles
```

Depois da criação do objeto `app` e da inclusão dos routers, monte a interface uma única vez:

```python
FRONTEND_PATH = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/dashboard", StaticFiles(directory=str(FRONTEND_PATH), html=True), name="dashboard")
```

Inicie o PostgreSQL e a aplicação no ambiente virtual já configurado:

```powershell
python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

Acesse http://127.0.0.1:8000/dashboard/ (não abra o HTML diretamente). A documentação da API permanece em /docs.

## Módulos

- Visão executiva: receita, margem, recebimentos, saldo aberto e vencido.
- Comercial: vendas por mês e mercado, ranking e participação acumulada dos produtos.
- Financeiro: recebimentos, estornos, meios de pagamento e perspectivas cambiais.
- Recebíveis: situação das parcelas, aging e inadimplência por mercado.
- Qualidade de dados: testes, modelos e reconciliação dos lotes.

Os filtros comerciais diários e os filtros mensais de produto são independentes devido à granularidade dos marts. O caixa usa a data do movimento; o saldo a receber usa a data de referência. Valores locais de moedas distintas não são somados.

O frontend consulta as APIs existentes na mesma origem. Não contém dados fixos nem credenciais. A versão de qualidade depende da última execução completa do dbt exportada em reporting/quality_summary.json.

## Validação

O código JavaScript foi verificado com Node.js; foram exercitadas as cinco seções, os parâmetros dos filtros e a recuperação após erro usando respostas simuladas e DOM simplificado. A renderização em navegador real e a integração com o banco PostgreSQL local ainda precisam ser verificadas.

Após montar a interface, confira as cinco páginas, os filtros e a ausência de erros no console do navegador (F12). Em seguida rode os testes da API existentes.

