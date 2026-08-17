# OCR de Imagens com Amazon Textract

Projeto prático do Bootcamp da Nublify no DIO — **Análise Avançada de Imagens e Texto com IA na AWS**.

O projeto envia uma imagem local ao Amazon Textract e transforma o resultado em arquivos reutilizáveis: texto puro, JSON completo e um relatório em Markdown. Ele demonstra o uso de OCR gerenciado para digitalizar documentos, notas fiscais, contratos e outros conteúdos escaneados.

![Exemplo do relatório gerado](assets/exemplo-resultado.svg)

## Tecnologias

- Python 3.10+
- [AWS Textract](https://aws.amazon.com/textract/)
- AWS SDK for Python (Boto3)

## Estrutura

```text
.
├── src/ocr_textract.py       # Aplicação de linha de comando
├── examples/                 # Coloque aqui as suas imagens de teste
├── output/                   # Resultados locais (ignorado pelo Git)
├── assets/                   # Material visual do README
├── requirements.txt
└── .env.example
```

O repositório já traz `examples/documento-demo.png`, uma imagem fictícia e sem dados pessoais para testar o fluxo.

## Como executar

1. Crie e ative um ambiente virtual:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Instale as dependências:

   ```powershell
   pip install -r requirements.txt
   ```

3. Configure credenciais AWS com permissão `textract:DetectDocumentText`. Uma opção é usar AWS CLI:

   ```powershell
   aws configure
   ```

   Como alternativa, copie `.env.example` para `.env` e preencha as variáveis. **Nunca envie credenciais ao GitHub.**

4. Salve uma imagem em `examples/` e rode:

   ```powershell
   python src/ocr_textract.py examples/documento.png --region us-east-1
   ```

Para analisar tabelas e pares chave-valor (por exemplo, formulários), use o modo avançado:

```powershell
python src/ocr_textract.py examples/formulario.png --analysis forms tables
```

Os arquivos são salvos em `output/`:

- `*.txt`: texto extraído;
- `*.json`: resposta integral do Textract;
- `*.md`: relatório legível, incluindo tabelas quando disponíveis.

## Processo realizado

1. Escolhi uma imagem com texto legível e boa resolução.
2. Configurei credenciais IAM com o menor privilégio necessário.
3. Enviei os bytes da imagem à API `DetectDocumentText` do Textract.
4. Filtrei os blocos do tipo `LINE` para compor o texto na ordem reconhecida.
5. Exportei o resultado em formatos adequados para auditoria, integração e apresentação.

## Insights e possibilidades

- O Textract preserva dados de confiança e localização de cada bloco, permitindo revisão humana de trechos incertos.
- O modo `AnalyzeDocument` adiciona extração de formulários e tabelas, útil em documentos financeiros e cadastros.
- Para grandes volumes ou PDFs multipágina, a evolução natural é armazenar os arquivos no Amazon S3 e usar as APIs assíncronas `StartDocumentTextDetection` e `GetDocumentTextDetection`.
- Uma aplicação real deve validar o tipo/tamanho do arquivo, evitar registrar conteúdo sensível e restringir as permissões IAM.

## Prints para a entrega na DIO

Depois de executar com uma imagem sua, inclua no README:

1. print do terminal mostrando o comando e os arquivos gerados;
2. print da imagem original;
3. print do arquivo `output/*.md` com o texto extraído.

Assim o repositório registra tanto o resultado quanto o raciocínio técnico do desafio.

## Referências

- [Documentação do Amazon Textract](https://docs.aws.amazon.com/textract/)
- [Boto3 — Textract](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/textract.html)

## Licença

Distribuído sob a licença MIT. Consulte [LICENSE](LICENSE).
