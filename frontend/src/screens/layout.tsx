import { useState } from "react"
import type { FormEvent } from "react"
import type { BookDetail, LayoutLanguage, LayoutTrim } from "@/book-types"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Field, Input } from "@/components/ui/field"
import { TextLink } from "@/components/ui/link"
import { CardTitle, Columns, PageTitle } from "@/screens/parts"

type Settings = { language: LayoutLanguage; page_start: number; trim: LayoutTrim; from_source: boolean }

export function LayoutScreen({ book, busy, onBack, onGenerate }: {
  book: BookDetail; busy: boolean; onBack: () => void; onGenerate: (settings: Settings) => void
}) {
  const job = book.layout_job
  const fromSource = !book.automatic_result?.files["pt-BR"]
  const hasSpanish = fromSource || Boolean(book.automatic_result?.files.es)
  const [language, setLanguage] = useState<LayoutLanguage>(hasSpanish ? job?.language ?? "pt-BR" : "pt-BR")
  const [page, setPage] = useState(String(job?.page_start ?? 1))
  const [trim, setTrim] = useState<LayoutTrim>(job?.trim ?? "original")
  const pdf = book.layouts?.[language]
  const running = job?.status === "running"

  function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onGenerate({ language, page_start: Number(page), trim, from_source: fromSource })
  }

  return <>
    <TextLink variant="back" onClick={onBack}>Voltar ao livro</TextLink>
    <PageTitle>Preparar miolo</PageTitle>
    <Columns
      main={<Card aria-labelledby="miolo-titulo">
        <CardTitle id="miolo-titulo" main>{book.name}</CardTitle>
        <p className="rv-muted">{fromSource ? "Use esta opção se o texto do Word importado já estiver aprovado." : "A prova será gerada a partir do Word da revisão atual."}</p>
        <form className="rv-stack rv-stack--sm" onSubmit={generate}>
          {hasSpanish && <Field id="miolo-idioma" label="Idioma">
            <select id="miolo-idioma" className="rv-input" value={language} onChange={event => setLanguage(event.target.value as LayoutLanguage)} disabled={running || busy}>
              <option value="pt-BR">Português</option><option value="es">Espanhol</option>
            </select>
          </Field>}
          <Field id="miolo-formato" label="Tamanho da página">
            <select id="miolo-formato" className="rv-input" value={trim} onChange={event => setTrim(event.target.value as LayoutTrim)} disabled={running || busy}>
              <option value="original">Mesmo tamanho do Word</option><option value="16x23">16 × 23 cm</option>
            </select>
          </Field>
          <Field id="miolo-pagina" label="Número da primeira página" help="Use 1 para um livro novo. Em outra parte, use o número que vem depois da última página da parte anterior.">
            <Input id="miolo-pagina" type="number" min={1} max={99999} required value={page} onChange={event => setPage(event.target.value)} disabled={running || busy} aria-describedby="miolo-pagina-help" />
          </Field>
          <Button type="submit" variant="primary" size="lg" block disabled={running || busy}>
            {running ? "Preparando miolo…" : pdf ? "Gerar nova prova" : "Gerar Word, PDF e EPUB"}
          </Button>
        </form>
        {job && <p className={job.status === "failed" ? "rv-error" : "rv-muted"} role={job.status === "failed" ? "alert" : "status"}>{job.message}</p>}
      </Card>}
      side={<Card variant="outline" aria-labelledby="miolo-arquivos">
        <CardTitle id="miolo-arquivos">Prova e arquivos</CardTitle>
        {pdf ? <>
          <p>{pdf.pages} {pdf.pages === 1 ? "página na prova" : "páginas na prova"} · Numeração a partir de {pdf.page_start}</p>
          {!!pdf.possible_blank_pages.length && <p className="rv-muted">Páginas possivelmente vazias no PDF: {pdf.possible_blank_pages.slice(0, 24).join(", ")}{pdf.possible_blank_pages.length > 24 ? "…" : ""}.</p>}
          {!!pdf.broken_reference_pages.length && <p className="rv-error">Referências quebradas nas páginas {pdf.broken_reference_pages.slice(0, 24).join(", ")}{pdf.broken_reference_pages.length > 24 ? "…" : ""} do PDF.</p>}
          {!!pdf.warnings.length && <ul>{pdf.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>}
          <p className="rv-muted">Confira no PDF o sumário, as imagens e a posição da numeração antes de usar os arquivos para publicação.</p>
          <a className="rv-link" href={`${pdf.files.pdf}?preview=1`} target="_blank" rel="noopener noreferrer">Abrir prova em PDF (nova aba)</a>
          <a className="rv-link" href={pdf.files.docx}>Baixar miolo em Word</a>
          <a className="rv-link" href={pdf.files.pdf}>Baixar prova em PDF</a>
          <a className="rv-link" href={pdf.files.epub}>Baixar EPUB</a>
        </> : <p className="rv-muted">Quando a prova ficar pronta, você poderá abrir o PDF aqui e baixar o Word e o EPUB.</p>}
      </Card>}
    />
  </>
}
