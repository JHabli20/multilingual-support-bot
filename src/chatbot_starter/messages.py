"""Fixed, human-written message templates in each supported language.

Everything the bot says that is not copied from a knowledge card lives here, so
a reviewer can read every possible sentence in one file.
"""

from __future__ import annotations

COMPANY = "Acme Streaming Agency Tools"

MESSAGES: dict[str, dict[str, str]] = {
    "greeting": {
        "en": "Hello, and welcome to Acme Streaming Agency Tools. Ask me about plans, seats, scheduling, reports or billing. Write STOP at any time to opt out.",
        "ar": "مرحبا بك في Acme Streaming Agency Tools. اسألني عن الخطط والمقاعد والجدولة والتقارير والفواتير. اكتب توقف في أي وقت لإيقاف الرسائل.",
        "es": "Hola, bienvenido a Acme Streaming Agency Tools. Pregúntame por planes, asientos, programación, informes o facturación. Escribe STOP en cualquier momento para darte de baja.",
        "fr": "Bonjour, et bienvenue chez Acme Streaming Agency Tools. Posez-moi vos questions sur les offres, les places, la planification, les rapports ou la facturation. Écrivez STOP à tout moment pour vous désinscrire.",
        "tr": "Merhaba, Acme Streaming Agency Tools'a hoş geldiniz. Planlar, koltuklar, zamanlama, raporlar veya faturalama hakkında sorabilirsiniz. İstediğiniz zaman STOP yazarak ayrılabilirsiniz.",
    },
    "thanks": {
        "en": "You are welcome. Write here any time.",
        "ar": "على الرحب والسعة. اكتب لنا في أي وقت.",
        "es": "De nada. Escribe aquí cuando quieras.",
        "fr": "Je vous en prie. Écrivez-nous quand vous voulez.",
        "tr": "Rica ederim. İstediğiniz zaman yazabilirsiniz.",
    },
    "handoff": {
        "en": "Thanks for your message. I cannot answer that reliably, so I am passing it to a teammate who will reply here as soon as possible.",
        "ar": "شكرا لرسالتك. لا أستطيع الإجابة عن هذا بشكل موثوق، لذلك سأحوله إلى أحد زملائنا وسيرد عليك هنا في أقرب وقت.",
        "es": "Gracias por tu mensaje. No puedo responder eso con seguridad, así que se lo paso a una persona del equipo que te responderá aquí lo antes posible.",
        "fr": "Merci pour votre message. Je ne peux pas répondre à cela de façon fiable, je le transmets donc à un collègue qui vous répondra ici dès que possible.",
        "tr": "Mesajınız için teşekkürler. Buna güvenilir bir cevap veremem, bu yüzden ekip arkadaşımıza iletiyorum. En kısa sürede burada yanıt verecek.",
    },
    "hot_ack": {
        "en": "Thank you, that is very helpful. I have passed your details to a teammate who will contact you here soon.",
        "ar": "شكرا لك، هذه معلومات مفيدة جدا. أرسلت تفاصيلك إلى أحد زملائنا وسيتواصل معك هنا قريبا.",
        "es": "Gracias, es muy útil. He pasado tus datos a una persona del equipo que te contactará aquí pronto.",
        "fr": "Merci, c'est très utile. J'ai transmis vos informations à un collègue qui vous contactera ici très bientôt.",
        "tr": "Teşekkürler, bu çok faydalı. Bilgilerinizi ekip arkadaşımıza ilettim, yakında sizinle burada iletişime geçecek.",
    },
    "hot_note": {
        "en": "I have also told a teammate about your setup, and they will contact you here.",
        "ar": "كما أبلغت أحد زملائنا بتفاصيلكم وسيتواصل معكم هنا.",
        "es": "También he avisado a una persona del equipo sobre tu caso y te contactará aquí.",
        "fr": "J'ai aussi prévenu un collègue de votre situation, et il vous contactera ici.",
        "tr": "Ayrıca durumunuzu bir ekip arkadaşımıza bildirdim, sizinle burada iletişime geçecek.",
    },
    "opt_out": {
        "en": "You are unsubscribed and will not get more messages from us. Write START if you change your mind.",
        "ar": "تم إلغاء اشتراكك ولن تصلك رسائل أخرى منا. اكتب ابدأ إذا غيرت رأيك.",
        "es": "Te has dado de baja y no recibirás más mensajes. Escribe START si cambias de opinión.",
        "fr": "Vous êtes désinscrit et ne recevrez plus de messages. Écrivez START si vous changez d'avis.",
        "tr": "Abonelikten çıkarıldınız ve artık mesaj almayacaksınız. Fikrinizi değiştirirseniz START yazın.",
    },
    "resumed": {
        "en": "Welcome back. Ask me anything about plans, seats, scheduling, reports or billing.",
        "ar": "أهلا بعودتك. اسألني عن الخطط والمقاعد والجدولة والتقارير والفواتير.",
        "es": "Bienvenido de nuevo. Pregúntame por planes, asientos, programación, informes o facturación.",
        "fr": "Bon retour. Posez-moi vos questions sur les offres, les places, la planification, les rapports ou la facturation.",
        "tr": "Tekrar hoş geldiniz. Planlar, koltuklar, zamanlama, raporlar veya faturalama hakkında sorabilirsiniz.",
    },
    "media": {
        "en": "Thanks. I can only read text messages, so please send your question as text.",
        "ar": "شكرا. أستطيع قراءة الرسائل النصية فقط، من فضلك أرسل سؤالك كنص.",
        "es": "Gracias. Solo puedo leer mensajes de texto, así que envía tu pregunta como texto.",
        "fr": "Merci. Je ne peux lire que les messages texte, merci d'envoyer votre question par écrit.",
        "tr": "Teşekkürler. Yalnızca metin mesajlarını okuyabiliyorum, lütfen sorunuzu yazı olarak gönderin.",
    },
    "budget": {
        "en": "We have reached the limit of automatic replies in this chat. A teammate will take over from here.",
        "ar": "وصلنا إلى حد الردود الآلية في هذه المحادثة. سيتولى أحد زملائنا المتابعة من هنا.",
        "es": "Hemos llegado al límite de respuestas automáticas en este chat. Una persona del equipo continuará desde aquí.",
        "fr": "Nous avons atteint la limite de réponses automatiques dans ce chat. Un collègue prendra le relais.",
        "tr": "Bu sohbette otomatik yanıt sınırına ulaştık. Bundan sonrasını bir ekip arkadaşımız devralacak.",
    },
}


def message(key: str, lang: str) -> str:
    table = MESSAGES[key]
    return table.get(lang) or table["en"]
