# Processamento automático

O fluxo completo cobre o escopo escolhido: revisão pt-BR, validação independente e aprovação registrada, tradução es-419, revisão bilíngue e geração dos Word. Na conferência por amostragem, todos os trechos têm verificações em código e a releitura independente se concentra no primeiro trecho de cada grupo de dez, nas pendências e nos casos sinalizados. O registro identifica os dois tipos de conferência.

Cada fase usa até oito chamadas simultâneas por padrão, configuráveis por `REVIEW_WORKERS`, salva resultados independentes e respeita parada e retomada. O modo só português entrega um Word. O modo de tradução direta usa o Word confirmado pelo autor, ou uma revisão já aprovada, e só roda as etapas em espanhol. As entregas bilíngues exigem cobertura espanhola completa, verificações atuais, ausência de alertas remanescentes e ZIP/XML válidos.

No automático, o modelo fornece exatamente um texto completo por parágrafo, com justificativa das mudanças. O código valida IDs, ordem, conteúdo e quebras e calcula diferenças sem sobreposições. Respostas inválidas têm uma segunda tentativa com feedback; pendências não descartam resultados válidos de outros trechos. Falhas de provedor e conflitos de estado interrompem o processamento.

Ambiguidades do original preservadas ficam em observações para o autor. Informações ausentes não são inventadas. Erros remanescentes das correções/traduções continuam bloqueando a entrega. Glossário efetivo considera palavras inteiras, expressões específicas, número, maiúsculas e contrações espanholas.

Receipts registram modelo, contrato, assinatura do conteúdo, alterações e observações. Mudanças no texto, glossário ou contrato invalidam resultados afetados. Uma entrega antiga não representa a revisão atual.

As regressões de software cobrem cobertura, filas, retomada, preservação, validação bilíngue, Word e HTTP. Fixtures são fictícias. A validação do software não certifica qualidade literária geral ou diagramação exigida por uma plataforma editorial.

Livros reais, resultados editoriais e provas pessoais permanecem fora do Git. Consulte [Operação](RUNBOOK.md) e [Publicação](PUBLICATION.md).
