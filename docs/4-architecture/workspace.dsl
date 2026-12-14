workspace "ShelterAdopt" "Adoption of cats and dogs from one city animal shelter." {

    model {
        adopter = person "Adopter" "Looks for a pet and sends an adoption request"
        manager = person "Shelter Manager" "Publishes pets, decides on requests and hands pets over"

        shelterAdopt = softwareSystem "ShelterAdopt" "Pets, adoption requests and their notifications for one shelter" {
            webApp = container "Web App" "Pages for adopters and for the shelter manager" "HTML, JavaScript" "Browser"
            api = container "API" "Business rules and the life cycle of an adoption request" "Python"
            database = container "Database" "Adopters, pets, adoption requests, notifications" "SQLite" "Database"
        }

        emailService = softwareSystem "E-mail Service" "Delivers e-mails to adopters and to the shelter manager" "External"

        adopter -> webApp "Browses pets and sends adoption requests with"
        manager -> webApp "Publishes pets and decides on requests with"
        webApp -> api "Sends requests and decisions to, and reads pets from" "JSON/HTTP"
        api -> database "Reads and writes adoption requests and notifications in" "SQL"
        api -> emailService "Sends notification e-mails through" "SMTP"
        emailService -> adopter "Delivers decisions on their requests to"
        emailService -> manager "Delivers new adoption requests to"
    }

    views {
        systemContext shelterAdopt "context" {
            include *
            autolayout tb
        }
        container shelterAdopt "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #8a8a8a
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
        }
    }
}
