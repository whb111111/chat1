import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { useEffect, useState } from "react"
import { Clock, User, Tag, ThumbsUp, Share2, MessageCircle, Heart, ChevronDown, ChevronUp, Twitter, Facebook, Wallet, ChevronLeft, ChevronRight, Copy, StickyNote } from "lucide-react"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog"
import { Toaster, toast } from 'sonner'


export default function AgentList() {
  console.log(props);
  // Pagination related state
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 5; // Display 5 cards per page

  // Ensure props is an array
  const agents = Array.isArray(props?.agents) ? props.agents : [];

  // Calculate pagination data
  const totalPages = Math.ceil(agents.length / itemsPerPage);
  const startIndex = (currentPage - 1) * itemsPerPage;
  const endIndex = startIndex + itemsPerPage;
  const currentAgents = agents.slice(startIndex, endIndex);

  // Pagination control function
  const goToPage = (page) => {
    setCurrentPage(Math.max(1, Math.min(page, totalPages)));
  };

  return (
    <div className="w-full max-w-4xl mx-auto space-y-4">
      {/* <Toaster richColors /> */}

      {/* List header information */}
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-semibold">Agent List ({agents.length} agents)</h2>
        <div className="text-sm text-gray-500">
          Page {currentPage} of {totalPages}
        </div>
      </div>

      {/* Agent card list */}
      <div className="space-y-3">
        {currentAgents.map((agent, index) => (
          <AgentCard key={agent.Agent_ID || index} props={agent} className={(index % 3) === 0 ? 'AgentCard1' : (index % 3) === 1 ? 'AgentCard2' : 'AgentCard3'} />
        ))}
      </div>

      {/* Pagination controls */}
      {/* {totalPages > 1 && (
        <div className="flex  items-center gap-2 mt-6" style={{ justifyContent: 'flex-end' }}>
          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage - 1)}
            disabled={currentPage === 1}
          >
            <ChevronLeft className="h-4 w-4" />
            Previous
          </Button>
          <div className="flex gap-1">
            {Array.from({ length: totalPages }, (_, i) => i + 1).map((page) => (
              <Button
                key={page}
                variant={currentPage === page ? "default" : "outline"}
                size="sm"
                onClick={() => goToPage(page)}
                className="min-w-[40px]"
              >
                {page}
              </Button>
            ))}
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage + 1)}
            disabled={currentPage === totalPages}
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )} */}
      {
        totalPages > 1 && (
          <div className="flex items-center gap-2 mt-6" style={{ justifyContent: 'flex-end' }}>
            <Button
              variant="outline"
              size="sm"
              onClick={() => goToPage(currentPage - 1)}
              disabled={currentPage === 1}
            >
              <ChevronLeft className="h-4 w-4" />
              Previous
            </Button>

            {/* 优化后的页码按钮 */}
            <div className="flex gap-1">
              {(() => {
                const pages = [];
                if (totalPages <= 7) {
                  for (let i = 1; i <= totalPages; i++) {
                    pages.push(i);
                  }
                } else {
                  if (currentPage <= 4) {
                    pages.push(1, 2, 3, 4, 5, '...', totalPages);
                  } else if (currentPage >= totalPages - 3) {
                    pages.push(1, '...', totalPages - 4, totalPages - 3, totalPages - 2, totalPages - 1, totalPages);
                  } else {
                    pages.push(1, '...', currentPage - 1, currentPage, currentPage + 1, '...', totalPages);
                  }
                }
                return pages.map((page, idx) =>
                  page === '...' ? (
                    <span key={idx} className="min-w-[40px] flex items-center justify-center">...</span>
                  ) : (
                    <Button
                      key={page}
                      variant={currentPage === page ? "default" : "outline"}
                      size="sm"
                      onClick={() => goToPage(page)}
                      className="min-w-[40px]"
                    >
                      {page}
                    </Button>
                  )
                );
              })()}
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={() => goToPage(currentPage + 1)}
              disabled={currentPage === totalPages}
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        )
      }

      {/* Empty state */}
      {agents.length === 0 && (
        <div className="text-center py-12 text-gray-500">
          <p>No agents found</p>
        </div>
      )}
    </div>
  );
}
//Empty
function EmptyDom() {
  return (
    <div className="emptyDom">
      <StickyNote></StickyNote>
      <div className="text">No Content To Show</div>
    </div>
  )
}
// Individual Agent card component
function AgentCard({ props, className }) {
  const { agentid } = props
  // const FetchUrl = `http://123.125.194.103:18000`
  const FetchUrl = `https://api.zen7.com`
  //get cookie
  const cookies = document.cookie;

  // 解析 Cookie
  function getCookieValue(name) {
    const value = `; ${cookies}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
  }

  // 获取 cl_access_token 的值
  // const clAccessToken = getCookieValue('cl_access_token');
  // console.log(clAccessToken, 'clAccessToken');
  const userStr = localStorage.getItem('userToken');

  const Authorization = userStr ? `Bearer ${userStr}` : ''
  // console.log(Authorization, 'Authorization');

  // const Authorization = clAccessToken ? `Bearer ${clAccessToken}` : ''
  // const Authorization = `Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJleHAiOjE3NTUxNzA1OTIsInN1YiI6ImQ3MzQwMjFlLWFhZjktNDRjNy1hYWI0LTlmYWM2N2M0MWIxOCIsImVtYWlsIjoiYWRtaW5AZXhhbXBsZS5jb20iLCJyb2xlIjoiYWRtaW4ifQ.O7Fl7DyUMC9KTUitATm_E-y-QUu9McWzpvlqE_tDviY`

  const Tabs = ["Overview", 'Content', 'Tools', 'Trade Info', "Server Config", "Comments"];
  // Tab state management
  const [activeTab, setActiveTab] = useState(0);
  // Dialog state and comment state
  const [showCommentDialog, setShowCommentDialog] = useState(false);
  const [commentText, setCommentText] = useState("");
  const [commentList, setcommentList] = useState([])
  // Share dialog state
  const [showShareDialog, setShowShareDialog] = useState(false);
  const [shareText, setShareText] = useState("");
  const [currShareId, setcurrShareId] = useState('')
  // Collapse state
  const [isExpanded, setIsExpanded] = useState(false);

  const [likesCount, setLikesCount] = useState(0);
  const [sharesCount, setSharesCount] = useState(0);
  const [commentsCount, setCommentsCount] = useState(0);
  const [heartsCount, setHeartsCount] = useState(0);
  const [isLiked, setisLiked] = useState(false)
  const [isHearted, setisHearted] = useState(false)

  const [jsonString, setJsonString] = useState("")

  useEffect(() => {
    try {
      // Pretty-print the JSON data with 2 spaces indentation
      setJsonString(JSON.stringify(props.config, null, 2))
    } catch (error) {
      setJsonString("Error: Could not parse JSON data.")
      console.error("Error stringifying JSON:", error)
    }
  }, [props])
  const HandleCopy = async () => {
    try {
      await navigator.clipboard.writeText(jsonString)
      toast.success("JSON copied to clipboard!")
    } catch (err) {
      toast.error("Failed to copy JSON.")
      console.error("Failed to copy JSON:", err)
    }
  }

  // Share functionality handler
  const handleShare = (platform) => {
    console.log(currShareId, platform);
    ToShare(currShareId, platform)

  };
  const truncateAddress = (address) => {
    return `${address.slice(0, 6)}...${address.slice(-4)}`
  }

  const LabelTit = (value) => {
    switch (value) {
      case 'READY':
        return <div className="ReadyLabel LabelTip">{value}</div>
        break;

      default:
        return <div className="PendingLabel LabelTip">{value}</div>
        break;
    }
  }
  //get AgentInfo
  const getAgentInfo = async (id) => {

    try {
      const response = await fetch(`${FetchUrl}/api/v1/agents-interact/summary/${id}`, {
        headers: {
          'Content-Type': 'application/json',
          "Authorization": Authorization
        },
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();
        const { total_likes, total_favorites, total_shares, total_comments, user_liked, user_favorited } = result
        setLikesCount(total_likes)
        setSharesCount(total_shares)
        setCommentsCount(total_comments)
        setHeartsCount(total_favorites)
        setisLiked(user_liked)
        setisHearted(user_favorited)
      } else {
        throw new Error('Network response was not ok');
      }
    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }


  //get Comments
  const getAgentCommentlist = async (id) => {

    try {
      const response = await fetch(`${FetchUrl}/api/v1/agents-interact/comments/${id}`, {
        headers: {
          'Content-Type': 'application/json',
          "Authorization": Authorization
        },
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();
        const { comments } = result
        setcommentList(comments)
      } else {
        throw new Error('Network response was not ok');
      }
    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }
  // toggle-like
  const ToggleLike = async (id) => {
    try {
      const response = await fetch(`${FetchUrl}/api/v1/agents-interact/toggle-like`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          "Authorization": Authorization
        },
        body: JSON.stringify({
          agent_id: id,
        }),
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();
        const { message } = result
        getAgentInfo(id)
        toast.success(message)
      } else {
        throw new Error('Network response was not ok');
      }

    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }
  // toggle-favorite
  const ToggleFavorite = async (id) => {
    try {
      const response = await fetch(`${FetchUrl}/api/v1/agents-interact/toggle-favorite`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          "Authorization": Authorization
        },
        body: JSON.stringify({
          agent_id: id,
        }),
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();
        const { message } = result
        toast.success(message)
        getAgentInfo(id)
      } else {
        throw new Error('Network response was not ok');
      }

    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }
  //share
  const ToShare = async (id = currShareId, platform) => {
    try {
      const response = await fetch(`${FetchUrl}/api/v1/agents-interact/share`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          "Authorization": Authorization
        },
        body: JSON.stringify({
          agent_id: id,
          platform: platform
        }),
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();

        toast.success('share success')
        getAgentInfo(id)
        const shareUrl = window.location.href;
        const text = encodeURIComponent(shareText || "Share this interesting Agent!");

        if (platform === 'twitter') {
          window.open(`https://twitter.com/intent/tweet?text=${text}&url=${shareUrl}`, '_blank');
        } else if (platform === 'facebook') {
          window.open(`https://www.facebook.com/sharer/sharer.php?u=${shareUrl}`, '_blank');
        }
        setShowShareDialog(false);
      } else {
        throw new Error('Network response was not ok');
      }

    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }
  //comment
  const ToComment = async (id, contentText) => {
    try {
      const response = await fetch(`${FetchUrl}/api/v1/agents-interact/comment`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          "Authorization": Authorization
        },
        body: JSON.stringify({
          agent_id: id,
          content: contentText,
          parent_comment_id: 0,
          reply_to_comment_id: 0

        }),
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();
        toast.success('comment success')
        setCommentText("");
        setShowCommentDialog(false);
        getAgentCommentlist(id)

      } else {
        throw new Error('Network response was not ok');
      }

    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }

  useEffect(() => {

    getAgentInfo(agentid)
    getAgentCommentlist(agentid)
    return () => {

    }
  }, [agentid])


  return (
    <Card className="w-full mb-4">
      <CardHeader className="AgentCardHeader flex ">
        <div className="AgentCardHeaderleftDom flex items-center ">
          <Avatar className={className}  >
            {props.name?.charAt(0).toUpperCase() || "A"}
          </Avatar>
          <CardTitle className="text-base font-medium">
            {props.name || 'Unnamed Agent'}
          </CardTitle>
          <>{LabelTit(props.status)}</>
        </div>
        <div className="AgentCardHeaderrightDom"></div>

      </CardHeader>
      <CardContent className='AgentCardContent flex space-between' >
        <div className="AgentCardContentLeft">
          <div className="logo">
            {
              props.chainid && <img src="public/images/11155111.png" alt="" />
            }
          </div>
          <div className="price">{props.price} USDT</div>
        </div>
        <div className="AgentCardContentRight">
          <div className='AgentCardContentRight-iconDom'>
            <div className="flex items-center">
              <ThumbsUp className={`h-4 w-4  ${isLiked ? 'text-red-500' : ''}`} onClick={() => {
                ToggleLike(props.agentid)
              }
              } />
              <span className="text-xs text-gray-500">{likesCount}</span>
            </div>
            <div className="flex  items-center">
              <Heart className={`h-4 w-4 ${isHearted ? 'text-red-500' : ''}`} onClick={() => {
                ToggleFavorite(props.agentid)
              }} />
              <span className="text-xs text-gray-500">{heartsCount}</span>
            </div>
            <div className="flex  items-center">
              <Share2 className="h-4 w-4 " onClick={() => {
                setcurrShareId(props.agentid)
                setShowShareDialog(true)
              }} />
              <span className="text-xs text-gray-500">{sharesCount}</span>
            </div>
            <div className="flex  items-center">
              <MessageCircle className="h-4 w-4 " onClick={
                () => {
                  setActiveTab(5)
                  setIsExpanded(true)
                }
              } />
              <span className="text-xs text-gray-500">{commentsCount}</span>
            </div>
          </div>
          <button
            className="ml-2 p-1 rounded-full "
            onClick={() => setIsExpanded(prev => !prev)}
            aria-label={isExpanded ? "Collapse content" : "Expand content"}
          >
            {isExpanded ? (
              <ChevronUp className="h-4 w-4 text-gray-500" />
            ) : (
              <ChevronDown className="h-4 w-4 text-gray-500" />
            )}
          </button>
        </div>
      </CardContent>

      {isExpanded && (
        <>
          <hr />
          <CardContent className='AgentCardContentExpand'>
            {/* agentdetail */}
            <div className="agentDetailDom">
              <div className="itemList">
                <div className="labelText">Agent ID:</div>
                <div className="valueShow">{props.agentid || ''}</div>
              </div>
              <div className="itemList">
                <div className="labelText">Created by:</div>
                <div className="valueShow">{props.createaddress ? truncateAddress(props.createaddress) : '--'}
                  <div className="timer">{new Date(props.created).toLocaleString()}</div>
                </div>
              </div>
              <div className="itemList">
                <div className="labelText">Current Owner:</div>
                <div className="valueShow">{props.owneraddress ? truncateAddress(props.owneraddress) : '--'}</div>
              </div>
              <div className="itemDes">{props.toolsdescription}</div>
            </div>
            {/* Tab titles */}
            <div className="isExpandTabsDom">
              {
                Tabs.map((tab, index) => {
                  return <div className={`isExpandItems ${index === activeTab ? 'active' : ''}`} onClick={() => {
                    setActiveTab(index)
                  }}>{tab}</div>
                })
              }
            </div>

            {/* Tab content */}
            <div className="TabContent">
              {activeTab === 0 && (
                <div className="space-y-4">
                  {
                    props.content ? <div className="contentCon1">{props.content}</div> : <EmptyDom></EmptyDom>
                  }

                </div>
              )}


              {activeTab === 1 && (
                <div className="space-y-4">
                  {
                    props.content ? <div className="contentCon2">{props.content}</div> : <EmptyDom></EmptyDom>
                  }
                </div>
              )}
              {activeTab === 2 && (
                <div className="space-y-4">
                  {
                    props.toolsdescription ? <div className="contentCon3">{props.toolsdescription}</div> : <EmptyDom></EmptyDom>
                  }
                </div>
              )}
              {activeTab === 3 && (
                <div className="space-y-4">
                  <div className="contentCon4">
                     <EmptyDom></EmptyDom>
                  </div>
                </div>
              )}
              {activeTab === 4 && (
                <div className="space-y-4">
                  <div className="contentCon5">
                    <pre>{jsonString}</pre>
                    <Copy className='copyIcon' onClick={HandleCopy}></Copy>
                  </div>
                  {/* <Button size="sm" onClick={() => navigator.clipboard.writeText(JSON.stringify(JSON.parse(props.agent_Config || '{}'), null, 2))}>
                  Copy
                </Button> */}
                </div>
              )}

              {activeTab === 5 && (
                <div className="space-y-4 ">
                  <div className="contentCon6">
                    <Textarea
                      placeholder="Add a comment..."
                      className="isExpandTab2TextArea"
                      rows={2}
                      value={commentText}
                      onChange={(e) => setCommentText(e.target.value)}
                    />
                    <div className="buttonGroup">
                      <Button className="cancleButton" onClick={() => {
                        setCommentText("");
                      }}>Cancel</Button>
                      <Button size="sm" className='commentButton' onClick={
                        () => {
                          if (commentText && commentText !== '') {
                            ToComment(props.agentid, commentText)
                            setCommentText("");
                          }

                        }
                      }>Submit Comment</Button>
                    </div>
                    <h3 className="Commentit">Comments ({commentList.length || '0'})</h3>
                    {
                      commentList.length !== 0 ? <div className="commentDom">
                        {
                          commentList.map((item, index) => {
                            return <div className="commentItem" key={index}>
                              <div className="commentCon">{item.content}</div>
                              <div className="commentUser">
                                <span className='userId'>{item.user_id}</span>
                                <span className="timer">{new Date(item.created_at).toLocaleDateString('zh-CN')}</span>
                              </div>
                            </div>
                          })
                        }
                      </div> : <div className="emptyText">No comments yet</div>
                    }
                  </div>
                  {/* Comment dialog */}
                  {/* <Dialog open={showCommentDialog} onOpenChange={setShowCommentDialog}>
                    <DialogContent className="sm:max-w-md">
                      <DialogHeader>
                        <DialogTitle>Confirm to submit comment</DialogTitle>
                      </DialogHeader>
                      <div className="py-4">
                        <p className="text-sm text-muted-foreground ">Are you sure to submit the following comment?</p>
                        <div className="bg-secondary p-3 rounded-md text-sm">
                          {commentText || ""}
                        </div>
                      </div>
                      <DialogFooter className="sm:justify-between">
                        <DialogClose asChild>
                          <Button type="button" variant="secondary">
                            Cancel
                          </Button>
                        </DialogClose>
                        <Button
                          type="button"
                          onClick={() => {
                            ToComment(props.agentid, commentText)
                            setCommentText("");
                            setShowCommentDialog(false);
                          }}
                        >
                          Confirm
                        </Button>
                      </DialogFooter>
                    </DialogContent>
                  </Dialog> */}
                </div>
              )}
            </div>
          </CardContent>
        </>

      )}

      {/* Share dialog */}
      <Dialog open={showShareDialog} onOpenChange={setShowShareDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Share to Social Media</DialogTitle>
          </DialogHeader>
          <div className="py-4">
            <Textarea
              value={shareText}
              onChange={(e) => setShareText(e.target.value)}
              className="mb-4 text-xs isExpandTab2TextArea"
              placeholder="Write something..."
            />
            <div className="flex justify-center gap-4">
              <Button onClick={() => ToShare(currShareId, 'twitter')} className="ShareButton TwitterButton">
                <Twitter className="h-4 w-4" />
                Twitter
              </Button>
              <Button onClick={() => ToShare(currShareId, 'facebook')} className="ShareButton FaceButton">
                <Facebook className="h-4 w-4" />
                Facebook
              </Button>
            </div>
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="secondary">
                Cancel
              </Button>
            </DialogClose>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

// Tab button component
function TabButton({ isActive, onClick, children }) {
  return (
    <button
      className={`px-4 py-2 ${isActive ? "border-b-2 border-primary font-medium" : "text-muted-foreground"}`}
      onClick={onClick}
    >
      {children}
    </button>
  );
}