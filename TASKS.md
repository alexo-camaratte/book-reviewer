# Estado do produto

Fluxo Git: `main` e o checkout principal; cada mudança passa por uma branch curta e um PR com `Required CI` verde, e a branch é apagada no merge. Sem `staging` neste projeto. Backups recuperáveis preservam o histórico das branches e arquivos locais removidos de worktrees auxiliares. A documentação de distribuição e os registros privados de operação têm finalidades separadas.

Implementado: importação Word, escopo integral ou por seções, revisão conservadora pt-BR, aprovação manual ou automática após validação, tradução es-419, revisão bilíngue, glossário, retomada e exportação.

O fluxo automático oferece conferência integral, conferência por amostragem, revisão só em português e tradução direta do português já aprovado.

A preparação de miolo gera Word, prova em PDF e EPUB a partir do texto aprovado, com configuração de página e verificação do sumário.

A distribuição funciona sem livros previamente importados. Dados, credenciais, manuscritos e entregáveis são locais e excluídos do Git. O operador decide quando processar seus arquivos.

Downloads de entregas prontas reutilizam os Word da revisão atual; o modo manual inicia o download após exportar, sem aguardar uma atualização completa da tela.

Evoluções dependentes de evidência: dataset literário rotulado, medição de correções indevidas/fidelidade/variante, auditoria narrativa entre capítulos e adequação da diagramação à plataforma editorial escolhida. Não há limiares de qualidade inventados nem certificação de revisão profissional.
