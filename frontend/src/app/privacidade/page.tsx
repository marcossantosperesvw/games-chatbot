import Link from "next/link";
import { BRAND_NAME } from "@/components/chat/brand";

export const metadata = { title: "Privacidade" };

export default function PrivacyPage() {
  return (
    <main className="mx-auto max-w-2xl space-y-5 px-6 py-12 leading-7">
      <h1 className="text-2xl font-semibold">Privacidade — {BRAND_NAME}</h1>
      <p>No piloto com DynamoDB, cada pergunta respondida, a resposta e seus anexos ficam associados a um cookie de sessão por até oito horas. Você pode reabrir o chat nesse navegador durante a sessão. A exclusão física dos registros expirados é assíncrona. Rascunhos ficam apenas na página. Sem banco, o histórico fica no sessionStorage da aba. O conteúdo da conversa atual é enviado à OpenAI para gerar respostas.</p>
      <p>As capas das recomendações são carregadas diretamente de images.igdb.com. Ao buscar uma capa, seu navegador envia à IGDB o endereço IP e o identificador da imagem, sem incluir o texto da conversa.</p>
      <p>Ao habilitar tutoriais, você autoriza o uso da YouTube Data API. Termos de busca relacionados à pergunta podem ser enviados ao Google. O agente é orientado a não incluir dados pessoais; evite inserir informações sensíveis nas perguntas. Não solicitamos login do YouTube.</p>
      <p>Os resultados incluem ID, título, canal e data da consulta. O backend usa cache temporário de uma hora para reduzir consultas. Um vídeo selecionado é salvo junto à mensagem na sessão. Os metadados expiram após 29 dias e são descartados ao recuperar ou salvar a sessão, com limpeza periódica enquanto a aba está ativa. A limpeza depende da execução do navegador; ao retornar a uma aba suspensa, recarregue a página.</p>
      <p>O player é carregado apenas após seu clique. A partir daí o YouTube pode receber informações como endereço IP e dados do navegador, usar tecnologias de armazenamento e exibir publicidade. Não baixamos vídeos nem controlamos o conteúdo ou a disponibilidade deles.</p>
      <p>Desmarque a opção de tutoriais para interromper novas buscas. Em um dispositivo compartilhado, feche as abas e limpe os cookies e dados do site para encerrar o acesso local ao histórico.</p>
      <p>Consulte os <a className="underline" href="https://www.youtube.com/t/terms">Termos de Serviço do YouTube</a> e a <a className="underline" href="https://policies.google.com/privacy">Política de Privacidade do Google</a>. Ao habilitar a opção, você concorda com esses termos e com esta política.</p>
      <Link href="/" className="underline">Voltar ao chat</Link>
    </main>
  );
}
