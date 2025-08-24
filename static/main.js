function httpFetch(url, action, token, data) {
    fetch(url, {
        method: action,
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + token
        },
        body: data
    }).then(response => {
        if (!response.ok) {
            alert(response.status);
            //   throw new Error('Network response was not ok');
        }
        return response.text();
    })
        .then(data => {
            //if (data.startsWith('fail')) {
            //    alertMsg(data);
            //    return;
            //}
     //       if (callback != null) callback(data);
        })
        //.catch(error => alertMsg("error:資料庫或網路錯誤，請通知系統管理員"));
        .catch(error => alert(error));
}


document.addEventListener('DOMContentLoaded', () => {
    const customSelects = document.querySelectorAll('.custom-select');

    customSelects.forEach(select => {
        const header = select.querySelector('.select-header');
        const optionsList = select.querySelector('.select-options');
        const inputList = select.querySelector('.input-options');
        const selectedItem = select.querySelector('.selected-item');
        const placeholderText = select.getAttribute('data-placeholder');

        // 點擊表頭來切換下拉式選單的顯示
        header.addEventListener('click', () => {
            header.classList.add("hide-element");
            //header.style.display = 'none';
            optionsList.classList.toggle('show');

            // 可選：切換圖示方向
            //   header.classList.toggle('active');        
        });

        // 點擊選項來選擇項目並關閉選單
        optionsList.addEventListener('click', (event) => {
            const clickedItem = event.target.closest('div');
            if (clickedItem) {
                const value = event.target.getAttribute('data-value');
                const old = selectedItem.textContent;
                const text = clickedItem.textContent;
                // 更新顯示的文字為選定的項目
                if (value !== null && value !== '') {
                    selectedItem.textContent = value + ' ' + text;
                    selectedItem.classList.remove('placeholder');
                }
                if (!clickedItem.classList.contains("input-group")) {
                    // 關閉下拉式選單
                    optionsList.classList.remove('show');
                    //header.classList.remove('active');
                    header.classList.remove('hide-element');
                    if (selectedItem.classList.contains("input-field")) {//處理閾值式資料
                        const t = document.getElementById("temperature").value.trim();
                        const h = document.getElementById("humid").value.trim();
                        if (t !== '' || h !== '') {
                            selectedItem.textContent = 'T:' + t + ' H:' + h;
                        }
                    }
                    else if (selectedItem.classList.contains("setup-name")) {
                        const device = document.getElementById("selected_device");
                        const data = updateDevicesName(optionsList, device.parentElement.nextElementSibling);
                        httpFetch("/setName", 'POST', null, JSON.stringify(data));
                    }
                }

                if (selectedItem.classList.contains("action-item")) {
                    var device = document.getElementById("selected_device").textContent;
                    device = device.split(' ');
                    var data = {};
                    if (old.split(' ')[0] !== value) {
                        data['action'] = value;
                        data['target'] = device[0];
                        httpFetch("/action", 'POST', null, JSON.stringify(data));
                    }
                }
                 
                //// 可選：發出一個自訂事件，方便其他程式碼監聽
                //const changeEvent = new CustomEvent('customChange', {
                //    detail: {
                //        value: value,
                //        text: text
                //    }
                //});
                //select.dispatchEvent(changeEvent);
            }
        });
    });   
});

function updateDevicesName(new_name, target) {
    const childs = new_name.children;
    const target_childs = target.children;
    var data = {};
    for (var i = 0; i < childs.length - 1; i++) {
        const port = childs[i].children[0].textContent[0];
        const name = childs[i].children[1].value;
        target_childs[i].setAttribute('data-value', port);
        target_childs[i].textContent = name;
        data[port] = name;
    }
    return data;
}

function createClickHandler(arg) {//arg is menu form
    return function (event) {
        if (!arg.contains(event.target)) {
            arg.classList.add("hide-element");
            window.removeEventListener('click', createClickHandler);
        }
    };
}
function action() {  
    const popup = document.getElementById("action-select-container");
    popup.classList.remove("hide-element");
    document.querySelector('body').addEventListener("click", createClickHandler(popup), true);
}

function setup() {
    const popup = document.getElementById("setup-select-container");
    popup.classList.remove("hide-element");
    document.querySelector('body').addEventListener("click", createClickHandler(popup), true);
}