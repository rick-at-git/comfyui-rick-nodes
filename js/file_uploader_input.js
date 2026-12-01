import { app } from "/scripts/app.js";
import { api } from "/scripts/api.js";

//debug
console.log("latent_loader_input 已成功載入")

app.registerExtension({
	name: "Comfy.LatentLoader_v2.Advanced.Input", // 更改擴充名稱以避免瀏覽器快取舊版程式
	async beforeRegisterNodeDef(nodeType, nodeData) {
		// debug, 印出所有包含 Latent 字眼的節點真實名稱
		//if (nodeData.name.toLowerCase().includes("latent")) {
		//	console.log("偵測到 Latent 相關節點，內部名稱為：", nodeData.name);
		//}

		if (nodeData.name === "MyLatentLoaderAdvanced_Input") {
			const onNodeCreated = nodeType.prototype.onNodeCreated;
			nodeType.prototype.onNodeCreated = function () {
				onNodeCreated?.apply(this, arguments);

				// 上傳檔案的共用函式
				const uploadFile = async (file) => {
					try {
						const body = new FormData();
						body.append("image", file);
						body.append("overwrite", "true");
						body.append("type", "input"); // 修改為上傳至 input 資料夾

						const resp = await api.fetchApi("/upload/image", {
							method: "POST",
							body,
						});

						if (resp.status === 200) {
							const data = await resp.json();
							// 組合子資料夾（若有）與檔名
							const path = `${data.subfolder ? `${data.subfolder}/` : ''}${data.name}`;
							const textWidget = this.widgets.find((w) => w.name === "latent_file");
							
							if (textWidget) {
								// 若為下拉選單（COMBO）且選項中尚未包含此新檔案，自動將其加入選項列表
								if (textWidget.options && Array.isArray(textWidget.options.values)) {
									if (!textWidget.options.values.includes(path)) {
										textWidget.options.values.push(path);
									}
								}
								textWidget.value = path;
								textWidget.callback?.(path); // 觸發數值變更回呼，確保介面同步更新
							}
						} else {
							alert(`上傳錯誤：${resp.status} - ${resp.statusText}`);
						}
					} catch (error) {
						console.error("上傳失敗：", error);
						alert(`上傳失敗：${error}`);
					}
				};

				// 「上傳」按鈕的邏輯
				this.addWidget("button", "upload_latent", "上傳 Latent", () => {
					const inputEl = document.createElement("input");
					inputEl.type = "file";
					inputEl.accept = ".latent,.safetensors"; // 同時接受 .latent / .safetensors
					document.body.appendChild(inputEl);
					
					const handleFileSelect = () => {
						if (inputEl.files.length > 0) {
							uploadFile(inputEl.files[0]);
						}
						inputEl.remove();
					};

					inputEl.addEventListener("change", handleFileSelect);
					inputEl.style.display = "none";
					inputEl.click();
				});

				// 拖曳事件處理
				this.onDragOver = function(e) {
					// 檢查拖曳的是否為檔案
					if (e.dataTransfer?.types.includes("Files")) {
						e.preventDefault(); // 關鍵：阻止瀏覽器預設行為，以允許拖放
						return true;
					}
					return false;
				};
	
				this.onDragDrop = async function(e) {
					e.preventDefault();  // 關鍵：阻止瀏覽器預設行為
					e.stopPropagation(); // 阻止事件冒泡
					
					let handled = false;
					for (const file of e.dataTransfer.files) {
						const lowerName = file.name.toLowerCase(); // 轉小寫以相容大寫副檔名
						if (lowerName.endsWith(".latent") || lowerName.endsWith(".safetensors") || lowerName.endsWith(".pem")) {
							await uploadFile(file); // 等待上傳完成
							handled = true;
							break; // 只處理第一個有效檔案
						}
					}
					return handled;
				};
			};
		}
	},
});