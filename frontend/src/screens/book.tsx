import { useEffect, useState } from "react"
import { DownloadIcon, PauseIcon } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { TextLink } from "@/components/ui/link"
import { StatusIcon } from "@/components/ui/notice"
import { Spinner } from "@/components/ui/spinner"
import { Steps } from "@/components/ui/steps"
import { SummaryRows } from "@/components/ui/summary-row"
import type { BookDetail } from "@/book-types"
import { cn } from "@/lib/utils"
import { openProblems, stageOf, stageTitle, steps } from "@/lib/screens"
import { useIsMobile } from "@/lib/viewport"
import { STAGE_NAMES, scopeLabel, termsLabel } from "@/lib/copy"
import { CardTitle, Columns, NumberedList, PageTitle } from "@/screens/parts"

export type BookView = "conferir" | "escolher-capitulos" | "orientacoes" | "glossario" | "observacoes" | "alertas" | "trechos" | "ajustar-espanhol" | "ajustar-texto" | "ajustar-portugues" | "recusar" | "revisar-manual" | "ajustar-manual" | "escrever-espanhol" | "novo-livro" | "preparar-miolo"

type BookScreenProps = { book: BookDetail; busy: boolean; go: (view: BookView) => void }

function startLabel(book: BookDetail) {
  return book.settings.scope === "whole" ? "Processar o livro completo" : "Processar os capítulos escolhidos"
}

function FilesCard({ portugueseOnly = false }: { portugueseOnly?: boolean }) {
  return (
    <Card variant="outline" aria-labelledby="arquivos-titulo">
      <CardTitle id="arquivos-titulo">Seus arquivos</CardTitle>
      <ul className="rv-summary">
        <li className="rv-summary__row"><span>Livro revisado em português</span><span className="rv-muted">Ainda não está pronto</span></li>
        {!portugueseOnly && <li className="rv-summary__row"><span>Livro em espanhol</span><span className="rv-muted">Ainda não está pronto</span></li>}
      </ul>
      <p className="rv-muted">{portugueseOnly ? "O Word revisado aparece aqui quando o trabalho terminar." : "Os dois arquivos Word aparecem aqui para baixar quando o processamento terminar."}</p>
    </Card>
  )
}

/** pronto-para-comecar: imported, nothing reviewed yet. */
export function ReadyScreen({ book, busy, go, onStart, onStartSpanish, onStartSelective, onStartPortuguese, otherBook }: BookScreenProps & { onStart: () => void; onStartSpanish?: () => void; onStartSelective?: () => void; onStartPortuguese?: () => void; otherBook?: { name: string; onFollow: () => void } }) {
  const mobile = useIsMobile()
  const locked = Boolean(otherBook)
  const terms = Object.keys(book.glossary).length
  const items = [
    { term: "O que será revisado", value: scopeLabel(book.settings.scope, book.settings.section_ids.length), action: locked ? undefined : <TextLink onClick={() => go("escolher-capitulos")}>Mudar</TextLink> },
    { term: "Orientações para a revisão", value: book.settings.instructions.trim() ? "Escritas" : "Nenhuma", action: locked ? undefined : <TextLink onClick={() => go("orientacoes")}>{book.settings.instructions.trim() ? "Ver e mudar" : "Escrever"}</TextLink> },
    { term: "Glossário da tradução", value: termsLabel(terms), action: locked ? undefined : <TextLink onClick={() => go("glossario")}>Ver e mudar</TextLink> },
    ...(mobile ? [] : [{ term: "Idiomas", value: "Português do Brasil → espanhol da América Latina" }]),
  ]
  return (
    <>
      <PageTitle eyebrow="Livro aberto">{book.name}</PageTitle>
      {otherBook && <div className="rv-notice" role="status"><p className="rv-notice__text"><strong>O Revisor está trabalhando em “{otherBook.name}”.</strong> Ele faz um livro por vez.</p><Button block={mobile} onClick={otherBook.onFollow}>Acompanhar {otherBook.name}</Button></div>}
      <Columns
        main={<Card aria-labelledby="comecar-titulo">
          <CardTitle id="comecar-titulo" main>{otherBook ? "Este livro está na fila" : "Tudo pronto para começar"}</CardTitle>
          <p className="rv-muted">{otherBook ? "Ele pode começar quando o outro terminar ou for pausado. O arquivo já está guardado." : "O livro foi importado. Agora o Revisor corrige o português, traduz para o espanhol e revisa a tradução, tudo em sequência."}</p>
          <SummaryRows items={items} />
          <Button variant="primary" size="lg" block onClick={onStart} disabled={busy || locked} aria-describedby="comecar-ajuda">{startLabel(book)}</Button>
          <p id="comecar-ajuda" className="rv-small rv-muted">{otherBook ? "Disponível quando o outro livro terminar ou for pausado." : "Livros longos levam um bom tempo. Você pode pausar e continuar depois sem perder nada."}</p>
          {onStartSelective && <div className="rv-stack rv-stack--xs">
            <Button block onClick={onStartSelective} disabled={busy || locked} aria-describedby="amostra-ajuda">Revisar e traduzir com conferência por amostragem</Button>
            <p id="amostra-ajuda" className="rv-small rv-muted">O Revisor confere a estrutura de todo o texto e faz uma segunda leitura na amostra e nos trechos sinalizados.</p>
          </div>}
          {onStartPortuguese && <Button block onClick={onStartPortuguese} disabled={busy || locked}>Revisar só o português</Button>}
          {onStartSpanish && <div className="rv-stack rv-stack--xs">
            <Button block onClick={onStartSpanish} disabled={busy || locked} aria-describedby="espanhol-ajuda">Traduzir português já revisado</Button>
            <p id="espanhol-ajuda" className="rv-small rv-muted">Use o texto do Word como está. O Revisor vai traduzir e conferir o espanhol.</p>
          </div>}
          {book.layout_available && !locked && <Button block onClick={() => go("preparar-miolo")}>Preparar miolo de um Word aprovado</Button>}
        </Card>}
        side={mobile ? undefined : <Card variant="outline" aria-labelledby="etapas-titulo">
          <CardTitle id="etapas-titulo">As quatro etapas</CardTitle>
          <NumberedList items={STAGE_NAMES} />
          <p className="rv-muted">No fim, você baixa dois arquivos Word.</p>
        </Card>}
      />
    </>
  )
}

function useNow() {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => { const timer = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer) }, [])
  return now
}

function since(seconds: number) {
  if (seconds < 60) return "menos de 1 min"
  const minutes = Math.floor(seconds / 60)
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}

/** acompanhar: the four stages while processing runs. */
export function ProgressScreen({ book, busy, go, onPause }: BookScreenProps & { onPause: () => void }) {
  const mobile = useIsMobile()
  const now = useNow()
  const job = book.job
  const stopping = job?.status === "stopping"
  const firstStage = job?.task === "automatic-es" ? 2 : 0
  const portugueseOnly = job?.task === "automatic-pt"
  const endStage = portugueseOnly ? 2 : 4
  const writingFiles = stageOf(book.progress) >= endStage
  const stage = Math.max(firstStage, Math.min(stageOf(book.progress), endStage - 1)) - firstStage
  const list = steps(book.progress, true).slice(firstStage, endStage).map(step => step.state !== "current" ? step : {
    ...step, working: !stopping,
    detail: <span className="rv-num" aria-live="polite">
      {job?.phase_total ? `${job.phase_processed ?? 0} de ${job.phase_total} trechos` : "Preparando os trechos"}
      {job?.started_at ? ` · trabalhando há ${since(Math.max(0, now / 1000 - job.started_at))}` : ""}
    </span>,
  })
  return (
    <>
      <PageTitle eyebrow="Livro aberto">{book.name}</PageTitle>
      <Columns
        main={<Card aria-labelledby="andamento-titulo">
          <div role="status" className="rv-stack rv-stack--xs">
            <p className="ui-label rv-accent">Etapa {stage + 1} de {list.length}</p>
            <CardTitle id="andamento-titulo" main>{writingFiles ? "Preparando o Word" : stageTitle(book.progress, true)}</CardTitle>
            <p className="rv-muted">O progresso é salvo a cada trecho. Se precisar parar, é só continuar depois.</p>
          </div>
          <Steps steps={list} />
          {writingFiles && !stopping && (
            <p className="rv-status-row" aria-live="polite">
              <Spinner size={18} />
              <span>{portugueseOnly ? "Gerando o Word revisado" : "Gerando e conferindo os dois arquivos Word"}{job?.started_at ? ` · trabalhando há ${since(Math.max(0, now / 1000 - job.started_at))}` : ""}</span>
            </p>
          )}
          <div className="rv-stack rv-stack--xs">
            <Button block={mobile} onClick={onPause} disabled={busy || stopping}><PauseIcon size={20} aria-hidden="true" />{stopping ? "Pausando…" : "Pausar"}</Button>
            <p className="rv-small rv-muted">Termina o que já começou e guarda o progresso.</p>
          </div>
        </Card>}
        side={<>
          <FilesCard portugueseOnly={portugueseOnly} />
          <Button block onClick={() => go("conferir")}>Ver o texto e as correções</Button>
        </>}
      />
    </>
  )
}

/** livro-pronto: both Word files ready. */
export function DoneScreen({ book, busy, go, onDownload, onTranslate }: BookScreenProps & { onDownload: (language: "pt-BR" | "es") => void; onTranslate: () => void }) {
  const notes = book.editorial_notes?.length ?? 0
  const unread = book.editorial_notes?.filter(note => !note.read).length ?? 0
  const spanishOnly = book.job?.task === "automatic-es"
  const portugueseOnly = !book.automatic_result?.files.es
  return (
    <>
      <PageTitle eyebrow="Livro aberto">{book.name}</PageTitle>
      <Columns
        main={<Card aria-labelledby="pronto-titulo">
          <div role="status" className="rv-status-row"><StatusIcon /><CardTitle id="pronto-titulo">Seu livro está pronto</CardTitle></div>
          <p className="rv-muted">{portugueseOnly ? "A revisão em português foi concluída." : spanishOnly ? "A tradução para o espanhol da América Latina foi concluída." : "Revisado em português e traduzido para o espanhol da América Latina."}</p>
          <div className="rv-stack rv-stack--sm">
            {!portugueseOnly && <Button variant="primary" size="lg" block className="rv-btn--start" onClick={() => onDownload("es")} disabled={busy}>
              <DownloadIcon size={20} aria-hidden="true" /><span className="rv-btn__text"><span>Baixar o livro em espanhol</span><span className="rv-btn__sub">Arquivo Word</span></span>
            </Button>}
            <Button variant={portugueseOnly ? "primary" : "secondary"} size="lg" block className="rv-btn--start" onClick={() => onDownload("pt-BR")} disabled={busy}>
              <DownloadIcon size={20} aria-hidden="true" /><span className="rv-btn__text"><span>{spanishOnly ? "Baixar o Word em português" : "Baixar o livro revisado em português"}</span><span className="rv-btn__sub rv-muted">Arquivo Word</span></span>
            </Button>
          </div>
          <p className="rv-small rv-muted">A formatação do Word foi preservada. A paginação pode mudar por causa do texto traduzido.</p>
        </Card>}
        side={<>
          {notes > 0 && <Card variant="outline" aria-labelledby="notas-titulo">
            <CardTitle id="notas-titulo">{!unread ? "Observações lidas" : unread === 1 ? "1 observação para você ler" : `${unread} observações para você ler`}</CardTitle>
            <p className="rv-muted">{unread ? "Em alguns pontos o texto original estava ambíguo. Ele foi mantido como estava, sem inventar nada, e as dúvidas ficaram anotadas." : `Você leu as ${notes === 1 ? "observação" : `${notes} observações`} deste livro.`}</p>
            <Button block onClick={() => go("observacoes")}>{unread ? "Ler as observações" : "Ver as observações"}</Button>
          </Card>}
          <div className={cn("rv-stack", "rv-stack--sm")}>
            {portugueseOnly && <Button block onClick={onTranslate} disabled={busy}>Traduzir o português revisado</Button>}
            {book.layout_available && <Button block onClick={() => go("preparar-miolo")}>Preparar miolo</Button>}
            <Button block onClick={() => go("conferir")}>Ver o texto e as correções</Button>
            <Button block onClick={() => go("novo-livro")}>Começar outro livro</Button>
          </div>
        </>}
      />
    </>
  )
}

type StoppedProps = BookScreenProps & { onContinue: () => void; disabled: boolean }

/** pausado and parou-no-meio: saved work, nothing running. */
export function StoppedScreen({ book, busy, go, onContinue, disabled, failed }: StoppedProps & { failed: boolean }) {
  const firstStage = book.job?.task === "automatic-es" ? 2 : 0
  const portugueseOnly = book.job?.task === "automatic-pt"
  const endStage = portugueseOnly ? 2 : 4
  const stage = Math.max(firstStage, Math.min(stageOf(book.progress), endStage - 1)) - firstStage
  const list = steps(book.progress, false).slice(firstStage, endStage)
  return (
    <>
      <PageTitle eyebrow="Livro aberto">{book.name}</PageTitle>
      <Columns
        main={<Card variant={failed ? "alert" : "default"} aria-labelledby="parado-titulo">
          {failed ? <>
            <div role="status" className="rv-status-row"><StatusIcon alert /><CardTitle id="parado-titulo">O trabalho parou no meio</CardTitle></div>
            <p className="rv-muted">Pode ter sido o computador desligando ou a internet caindo. O que já foi feito está salvo.</p>
          </> : <div role="status" className="rv-stack rv-stack--xs">
            <p className="ui-label rv-muted">Pausado na etapa {stage + 1} de {list.length}</p>
            <CardTitle id="parado-titulo" main>O trabalho está pausado</CardTitle>
            <p className="rv-muted">Está tudo salvo. É só continuar quando quiser.</p>
          </div>}
          <Steps steps={list} />
          <Button variant="primary" size="lg" block onClick={onContinue} disabled={busy || disabled}>{failed ? "Continuar de onde parou" : "Continuar"}</Button>
          {disabled && <p className="rv-small rv-muted">Disponível quando o outro livro terminar ou for pausado.</p>}
        </Card>}
        side={<>
          <FilesCard portugueseOnly={portugueseOnly} />
          <Button block onClick={() => go("conferir")}>Ver o texto e as correções</Button>
        </>}
      />
    </>
  )
}

/** precisa-de-atencao: some chunks could not be finished. */
export function AttentionScreen({ book, busy, onContinue, disabled, onOpenChunk, onManual, onSpanish, onTakeSpanish }: StoppedProps & { onOpenChunk: (chunkId: string) => unknown; onManual: (chunkId: string) => unknown; onSpanish: (chunkId: string) => unknown; onTakeSpanish: (chunkId: string) => unknown }) {
  const problems = openProblems(book)
  const count = problems.length
  if (count === 0) return (
    <>
      <PageTitle eyebrow="Livro aberto">{book.name}</PageTitle>
      <Card aria-labelledby="atencao-titulo">
        <div className="rv-stack">
          <CardTitle id="atencao-titulo">Pendências resolvidas</CardTitle>
          <p className="rv-muted">Você completou os trechos que precisavam de atenção. Continue para conferir o livro e gerar os arquivos Word.</p>
          <Button variant="primary" size="lg" block onClick={onContinue} disabled={busy || disabled}>Gerar os arquivos Word</Button>
        </div>
      </Card>
    </>
  )
  return (
    <>
      <PageTitle eyebrow="Livro aberto">{book.name}</PageTitle>
      <Columns
        main={<Card variant="alert" aria-labelledby="atencao-titulo">
          <div role="status" className="rv-status-row"><StatusIcon alert /><CardTitle id="atencao-titulo">{count === 1 ? "1 trecho precisa de atenção" : `${count} trechos precisam de atenção`}</CardTitle></div>
          <p className="rv-muted">O resto do livro está salvo. {count === 1 ? "Tente esse trecho de novo." : "Tente esses trechos de novo."} Se o aviso continuar, abra o trecho para ver o que houve.</p>
          <ul className="rv-summary">
            {problems.map((problem, index) => (
              <li key={`${problem.chunk_id}-${index}`} className="rv-summary__row">
                <span className="rv-stack rv-stack--xs">
                  <span className="rv-small rv-muted">Trecho {problem.index ?? index + 1} · na etapa “{problem.phase.toLowerCase()}”</span>
                  {problem.title && <span className="ui-strong">{problem.title}</span>}
                  <span>{problem.message}</span>
                </span>
                {(() => {
                  const chunk = book.chunks.find(item => item.id === problem.chunk_id)
                  return (
                    <div className="rv-actions">
                      {chunk?.author_handled ? <Button onClick={() => onSpanish(problem.chunk_id)} disabled={busy}>Escrever o espanhol</Button>
                        : chunk?.status !== "approved" ? <Button onClick={() => onManual(problem.chunk_id)} disabled={busy}>Revisar manualmente</Button>
                        : chunk.translated && <Button onClick={() => onTakeSpanish(problem.chunk_id)} disabled={busy || disabled}>Escrever o espanhol à mão</Button>}
                      <TextLink onClick={() => onOpenChunk(problem.chunk_id)}>Abrir este trecho</TextLink>
                    </div>
                  )
                })()}
              </li>
            ))}
          </ul>
          <Button variant="primary" size="lg" block onClick={onContinue} disabled={busy || disabled}>{count === 1 ? "Tentar esse trecho de novo" : "Tentar esses trechos de novo"}</Button>
        </Card>}
        side={<Card variant="outline" aria-labelledby="como-titulo">
          <CardTitle id="como-titulo">Como está o livro</CardTitle>
          <Steps steps={steps(book.progress, false).slice(book.job?.task === "automatic-es" ? 2 : 0)} />
          <p className="rv-muted">Os arquivos Word só ficam prontos quando todos os trechos estiverem completos.</p>
        </Card>}
      />
    </>
  )
}
